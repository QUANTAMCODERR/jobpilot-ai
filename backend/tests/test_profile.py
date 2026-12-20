from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID
import jwt
from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.database.pool import get_db_connection
from app.main import app

TEST_JWT_SECRET = "test-only-jwt-secret-minimum-32-bytes-long!"
TEST_SUPABASE_URL = "https://example.supabase.co"
USER_A_ID = "11111111-1111-1111-1111-111111111111"
USER_B_ID = "22222222-2222-2222-2222-222222222222"


class FakeProfileConnection:
    def __init__(self, store: dict[UUID, dict[str, Any]]) -> None:
        self.store = store

    async def fetchrow(self, query: str, *args: Any) -> dict[str, Any] | None:
        normalized = " ".join(query.split())
        if normalized.startswith("SELECT "):
            user_id = args[0]
            return self.store.get(user_id)

        if normalized.startswith("INSERT INTO public.profiles"):
            user_id, email, full_name = args[0], args[1], args[2]
            if user_id in self.store:
                return None
            now = datetime.now(timezone.utc)
            row = {
                "id": user_id,
                "email": email,
                "full_name": full_name,
                "headline": None,
                "target_roles": [
                    "Frontend Developer",
                    "MERN Stack Developer",
                    "React Developer",
                ],
                "target_locations": ["India", "Remote"],
                "years_of_experience": None,
                "phone": None,
                "location": None,
                "linkedin_url": None,
                "github_url": None,
                "portfolio_url": None,
                "automation_enabled": True,
                "created_at": now,
                "updated_at": now,
            }
            self.store[user_id] = row
            return row

        if normalized.startswith("UPDATE public.profiles SET "):
            user_id = args[0]
            row = self.store.get(user_id)
            if row is None:
                return None
            set_part = normalized.split(" SET ", 1)[1].split(" WHERE ", 1)[0]
            assignments = [part.strip() for part in set_part.split(",")]
            for assignment, value in zip(assignments, args[1:]):
                column = assignment.split("=", 1)[0].strip()
                row[column] = value
            row["updated_at"] = datetime.now(timezone.utc)
            return row

        raise AssertionError(f"Unexpected query in test: {normalized}")


def get_test_settings() -> Settings:
    return Settings(
        APP_ENV="test",
        SUPABASE_URL=TEST_SUPABASE_URL,
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
    )


def make_token(user_id: str, email: str, full_name: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "email": email,
        "role": "authenticated",
        "aud": "authenticated",
        "iss": f"{TEST_SUPABASE_URL}/auth/v1",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=30)).timestamp()),
        "user_metadata": {"full_name": full_name},
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm="HS256")


def test_profile_endpoints_require_auth() -> None:
    client = TestClient(app)
    assert client.get("/api/v1/profile").status_code == 401
    assert client.put("/api/v1/profile", json={"headline": "Dev"}).status_code == 401


def test_get_profile_auto_creates_with_defaults() -> None:
    store: dict[UUID, dict[str, Any]] = {}
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: FakeProfileConnection(store)
    try:
        token_a = make_token(USER_A_ID, "usera@example.com", "User A")
        client = TestClient(app)

        res = client.get(
            "/api/v1/profile",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["id"] == USER_A_ID
        assert body["email"] == "usera@example.com"
        assert body["full_name"] == "User A"
        assert body["automation_enabled"] is True
        assert "React Developer" in body["target_roles"]
    finally:
        app.dependency_overrides.clear()


def test_profile_ownership_isolation_prevents_cross_user_tampering() -> None:
    store: dict[UUID, dict[str, Any]] = {}
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: FakeProfileConnection(store)
    try:
        token_a = make_token(USER_A_ID, "usera@example.com", "User A")
        token_b = make_token(USER_B_ID, "userb@example.com", "User B")
        client = TestClient(app)

        assert (
            client.get(
                "/api/v1/profile",
                headers={"Authorization": f"Bearer {token_a}"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/profile",
                headers={"Authorization": f"Bearer {token_b}"},
            ).status_code
            == 200
        )

        # User A attempts to include User B's id and fake email in PUT body
        update_res = client.put(
            "/api/v1/profile",
            headers={"Authorization": f"Bearer {token_a}"},
            json={
                "id": USER_B_ID,
                "email": "hijacked@example.com",
                "headline": "MERN Stack Developer",
                "years_of_experience": 1.5,
                "automation_enabled": False,
            },
        )
        assert update_res.status_code == 200
        updated_a = update_res.json()
        assert updated_a["id"] == USER_A_ID
        assert updated_a["email"] == "usera@example.com"
        assert updated_a["headline"] == "MERN Stack Developer"
        assert updated_a["years_of_experience"] == 1.5
        assert updated_a["automation_enabled"] is False

        # Verify User B's profile remained completely untouched
        res_b = client.get(
            "/api/v1/profile",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        assert res_b.status_code == 200
        profile_b = res_b.json()
        assert profile_b["id"] == USER_B_ID
        assert profile_b["headline"] is None
        assert profile_b["automation_enabled"] is True
    finally:
        app.dependency_overrides.clear()


def test_profile_update_rejects_invalid_values() -> None:
    store: dict[UUID, dict[str, Any]] = {}
    app.dependency_overrides[get_settings] = get_test_settings
    app.dependency_overrides[get_db_connection] = lambda: FakeProfileConnection(store)
    try:
        token_a = make_token(USER_A_ID, "usera@example.com", "User A")
        client = TestClient(app)

        bad_yoe = client.put(
            "/api/v1/profile",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"years_of_experience": -1},
        )
        assert bad_yoe.status_code == 422

        empty_roles = client.put(
            "/api/v1/profile",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"target_roles": ["   "]},
        )
        assert empty_roles.status_code == 422
    finally:
        app.dependency_overrides.clear()