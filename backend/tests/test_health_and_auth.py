from datetime import datetime, timedelta, timezone
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.main import app

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def create_test_token(expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "11111111-2222-3333-4444-555555555555",
        "email": "tushar@example.com",
        "role": "authenticated",
        "aud": "authenticated",
        "iss": f"{TEST_SUPABASE_URL}/auth/v1",
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "user_metadata": {"full_name": "Tushar Gujjanwar"},
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def test_root_and_v1_health() -> None:
    client = TestClient(app)

    root_res = client.get("/health")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "ok"

    v1_res = client.get("/api/v1/health")
    assert v1_res.status_code == 200
    assert v1_res.json()["version"] == "v1"


def test_auth_me_requires_token() -> None:
    client = TestClient(app)
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401


def test_auth_me_rejects_invalid_token() -> None:
    app.dependency_overrides[get_settings] = get_test_settings
    try:
        client = TestClient(app)
        res = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        assert res.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_auth_me_rejects_expired_token() -> None:
    app.dependency_overrides[get_settings] = get_test_settings
    try:
        expired_token = create_test_token(timedelta(minutes=-5))
        client = TestClient(app)
        res = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert res.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_auth_me_accepts_valid_token() -> None:
    app.dependency_overrides[get_settings] = get_test_settings
    try:
        valid_token = create_test_token(timedelta(minutes=30))
        client = TestClient(app)
        res = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {valid_token}"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["id"] == "11111111-2222-3333-4444-555555555555"
        assert body["email"] == "tushar@example.com"
        assert body["full_name"] == "Tushar Gujjanwar"
    finally:
        app.dependency_overrides.clear()