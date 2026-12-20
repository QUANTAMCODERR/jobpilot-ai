from functools import lru_cache
from typing import Any
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


class AuthenticatedUser(BaseModel):
    id: str
    email: str | None = None
    role: str | None = None
    full_name: str | None = None


@lru_cache
def get_jwk_client(jwks_url: str, cache_ttl: int) -> PyJWKClient:
    return PyJWKClient(
        jwks_url,
        cache_keys=True,
        lifespan=cache_ttl,
    )


def verify_supabase_token(token: str, settings: Settings) -> dict[str, Any]:
    if not settings.SUPABASE_URL:
        logger.error("SUPABASE_URL is not configured on the backend.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication provider is not configured.",
        )

    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token header.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if not algorithm:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing token signing algorithm.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        if algorithm == "HS256":
            if not settings.SUPABASE_JWT_SECRET:
                logger.error("HS256 token received but SUPABASE_JWT_SECRET is missing.")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="JWT secret is not configured for HS256 verification.",
                )
            signing_key: Any = settings.SUPABASE_JWT_SECRET
        elif algorithm in ("ES256", "RS256"):
            jwk_client = get_jwk_client(
                settings.supabase_jwks_url,
                settings.SUPABASE_JWKS_CACHE_TTL_SECONDS,
            )
            signing_key = jwk_client.get_signing_key_from_jwt(token).key
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unsupported token signing algorithm.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[algorithm],
            audience="authenticated",
            issuer=settings.supabase_issuer,
        )
        return payload
    except HTTPException:
        raise
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or untrusted authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = verify_supabase_token(credentials.credentials, settings)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token is missing user subject claim.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_metadata = payload.get("user_metadata") or {}
    return AuthenticatedUser(
        id=str(user_id),
        email=payload.get("email"),
        role=payload.get("role"),
        full_name=user_metadata.get("full_name"),
    )