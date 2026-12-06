from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from app.api.deps import require_college_scope
from app.core.errors import AppError
from app.core.security import CurrentUser
from tests import helpers


async def test_me_requires_authentication(client) -> None:
    response = await client.get("/api/v1/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_me_rejects_non_bearer_scheme(client) -> None:
    response = await client.get(
        "/api/v1/me", headers={"Authorization": f"Basic {helpers.mint_token(helpers.STUDENT_ID)}"}
    )

    assert response.status_code == 401


async def test_me_rejects_invalid_token(client) -> None:
    response = await client.get("/api/v1/me", headers={"Authorization": "Bearer garbage"})

    assert response.status_code == 401


async def test_me_returns_student_profile(client) -> None:
    response = await client.get("/api/v1/me", headers=helpers.auth_header(helpers.STUDENT_ID))

    assert response.status_code == 200
    assert response.json() == {
        "id": str(helpers.STUDENT_ID),
        "role": "student",
        "email": "priya@rolefizz.local",
        "full_name": "Priya Sharma",
        "college_id": None,
    }


async def test_me_returns_college_scope(client) -> None:
    response = await client.get("/api/v1/me", headers=helpers.auth_header(helpers.COLLEGE_USER_ID))

    assert response.status_code == 200
    assert response.json()["role"] == "college"
    assert response.json()["college_id"] == str(helpers.COLLEGE_ID)


@pytest.mark.parametrize(
    ("user_id", "role"),
    [
        (helpers.STUDENT_ID, "student"),
        (helpers.INTERVIEWER_ID, "interviewer"),
        (helpers.ADMIN_ID, "admin"),
        (helpers.COLLEGE_USER_ID, "college"),
    ],
)
async def test_me_returns_each_seeded_role(client, user_id, role) -> None:
    response = await client.get("/api/v1/me", headers=helpers.auth_header(user_id))

    assert response.status_code == 200
    assert response.json()["id"] == str(user_id)
    assert response.json()["role"] == role


def _college_user(college_id):
    return CurrentUser(
        id=helpers.COLLEGE_USER_ID,
        role="college",
        email="college@rolefizz.local",
        full_name="College Coordinator",
        college_id=college_id,
    )


async def test_college_scope_guard_allows_same_college() -> None:
    user = _college_user(helpers.COLLEGE_ID)
    assert await require_college_scope(helpers.COLLEGE_ID, user) is user


async def test_college_scope_guard_blocks_other_college() -> None:
    user = _college_user(uuid4())

    with pytest.raises(AppError) as excinfo:
        await require_college_scope(helpers.COLLEGE_ID, user)

    assert excinfo.value.status_code == 403
    assert excinfo.value.code == "forbidden"


async def test_college_scope_guard_blocks_non_college_roles() -> None:
    user = CurrentUser(
        id=helpers.ADMIN_ID,
        role="admin",
        email="admin@rolefizz.local",
        full_name="Admin User",
        college_id=None,
    )

    with pytest.raises(AppError) as excinfo:
        await require_college_scope(helpers.COLLEGE_ID, user)

    assert excinfo.value.status_code == 403


async def test_role_comes_from_profile_not_token_claims(client) -> None:
    """A forged `role` claim must never grant privileges: profiles.role wins."""
    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(helpers.STUDENT_ID),
            "aud": "authenticated",
            "role": "admin",
            "user_metadata": {"role": "admin"},
            "iat": now,
            "exp": now + timedelta(hours=1),
        },
        helpers.TEST_JWT_SECRET,
        algorithm="HS256",
    )

    response = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["role"] == "student"


async def test_token_without_profile_is_forbidden(client) -> None:
    response = await client.get("/api/v1/me", headers=helpers.auth_header(uuid4()))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "profile_missing"


async def test_admin_endpoint_rejects_student(client) -> None:
    response = await client.get(
        "/api/v1/admin/whoami", headers=helpers.auth_header(helpers.STUDENT_ID)
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_admin_endpoint_allows_admin(client) -> None:
    response = await client.get(
        "/api/v1/admin/whoami", headers=helpers.auth_header(helpers.ADMIN_ID)
    )

    assert response.status_code == 200
    assert response.json() == {"id": str(helpers.ADMIN_ID), "role": "admin"}


async def test_expired_token_is_rejected(client) -> None:
    headers = helpers.auth_header(helpers.STUDENT_ID, lifetime=timedelta(seconds=-60))

    response = await client.get("/api/v1/me", headers=headers)

    assert response.status_code == 401


async def test_cors_preflight_allows_authorization_header(client) -> None:
    response = await client.options(
        "/api/v1/me",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
