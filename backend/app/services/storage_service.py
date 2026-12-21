from pathlib import Path
import re
from urllib.parse import quote
import httpx
from fastapi import HTTPException, status

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name.strip()
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned or "resume"


class SupabaseStorageService:
    def _get_auth_headers(self, settings: Settings) -> dict[str, str]:
        if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Supabase Storage credentials are not configured on backend.",
            )
        return {
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
        }

    async def upload_private_file(
        self,
        settings: Settings,
        object_path: str,
        file_bytes: bytes,
        content_type: str,
    ) -> str:
        headers = {
            **self._get_auth_headers(settings),
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        encoded_path = quote(object_path, safe="/")
        url = (
            f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/"
            f"{settings.SUPABASE_STORAGE_BUCKET}/{encoded_path}"
        )

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers, content=file_bytes)

        if response.status_code not in (200, 201):
            logger.error(
                "Supabase Storage upload failed (%s): %s",
                response.status_code,
                response.text,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to store resume file securely.",
            )

        return object_path

    async def create_signed_download_url(
        self,
        settings: Settings,
        object_path: str,
        expires_in_seconds: int = 60,
    ) -> str:
        headers = {
            **self._get_auth_headers(settings),
            "Content-Type": "application/json",
        }
        encoded_path = quote(object_path, safe="/")
        url = (
            f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/sign/"
            f"{settings.SUPABASE_STORAGE_BUCKET}/{encoded_path}"
        )

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                url,
                headers=headers,
                json={"expiresIn": expires_in_seconds},
            )

        if response.status_code != 200:
            logger.error(
                "Supabase signed URL generation failed (%s): %s",
                response.status_code,
                response.text,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Could not generate temporary resume download link.",
            )

        signed_path = response.json().get("signedURL")
        if not signed_path:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Invalid signed URL response from storage.",
            )
        if signed_path.startswith("http"):
            return signed_path
        return f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1{signed_path}"

    async def delete_private_file(
        self,
        settings: Settings,
        object_path: str,
    ) -> None:
        headers = self._get_auth_headers(settings)
        encoded_path = quote(object_path, safe="/")
        url = (
            f"{settings.SUPABASE_URL.rstrip('/')}/storage/v1/object/"
            f"{settings.SUPABASE_STORAGE_BUCKET}/{encoded_path}"
        )

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.delete(url, headers=headers)

        if response.status_code not in (200, 204, 404):
            logger.warning(
                "Supabase Storage delete returned %s: %s",
                response.status_code,
                response.text,
            )