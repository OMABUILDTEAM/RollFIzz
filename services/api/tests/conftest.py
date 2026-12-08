"""Test harness: local Postgres schema reset, app factory, and HTTP client."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import asyncpg
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.db.session import dispose_database
from app.factory import create_app
from tests import helpers

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[1]
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"
AUTH_SHIM = API_ROOT / "tests" / "sql" / "00_auth_shim.sql"

_COLLEGE = (
    helpers.COLLEGE_ID,
    "Demo College",
    "demo.rolefizz.local",
)
_USERS = [
    (helpers.STUDENT_ID, "priya@rolefizz.local", "student", "Priya Sharma", None),
    (helpers.INTERVIEWER_ID, "arjun@rolefizz.local", "interviewer", "Arjun Mehta", None),
    (helpers.ADMIN_ID, "admin@rolefizz.local", "admin", "Admin User", None),
    (
        helpers.COLLEGE_USER_ID,
        "college@rolefizz.local",
        "college",
        "College Coordinator",
        helpers.COLLEGE_ID,
    ),
]


async def _prepare_database() -> None:
    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        await conn.execute("DROP SCHEMA IF EXISTS auth CASCADE")
        await conn.execute("CREATE SCHEMA public")
        await conn.execute(AUTH_SHIM.read_text(encoding="utf-8"))

        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            async with conn.transaction():
                await conn.execute(migration.read_text(encoding="utf-8"))

        await conn.execute(
            "INSERT INTO colleges (id, name, domain) VALUES ($1, $2, $3)",
            *_COLLEGE,
        )

        for user_id, email, role, full_name, college_id in _USERS:
            await conn.execute(
                """
                INSERT INTO auth.users (id, email, raw_app_meta_data, raw_user_meta_data)
                VALUES ($1, $2, $3::jsonb, $4::jsonb)
                """,
                user_id,
                email,
                f'{{"role": "{role}"}}',
                f'{{"full_name": "{full_name}"}}',
            )
            await conn.execute(
                "UPDATE profiles SET role = $2::user_role, college_id = $3 WHERE id = $1",
                user_id,
                role,
                college_id,
            )

        await conn.execute(
            "INSERT INTO export_allowances (student_id) VALUES ($1)",
            helpers.STUDENT_ID,
        )
    finally:
        await conn.close()


@pytest.fixture(scope="session")
def database() -> Iterator[str]:
    """Rebuild the schema once per session against the local/CI Postgres."""
    try:
        asyncio.run(_prepare_database())
    except OSError as exc:  # pragma: no cover - environment guidance
        pytest.skip(
            f"Postgres is not reachable at {helpers.raw_database_url()} ({exc}). "
            "Run `uv run python scripts/dev_db.py init` or set TEST_DATABASE_URL."
        )
    except asyncpg.PostgresError as exc:  # pragma: no cover - environment guidance
        pytest.fail(f"Could not prepare the test database: {exc}")
    yield helpers.database_url()


@pytest.fixture
def settings(database: str, tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        database_url=database,
        supabase_jwt_secret=helpers.TEST_JWT_SECRET,
        supabase_url="",
        api_cors_origins="http://localhost:3000",
        log_level="WARNING",
        storage_backend="local",
        storage_local_root=str(tmp_path / "storage"),
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[object]:
    application = create_app(settings)
    try:
        yield application
    finally:
        await dispose_database()


@pytest.fixture
async def client(app: object) -> AsyncIterator[AsyncClient]:
    async with app.router.lifespan_context(app):  # type: ignore[attr-defined]
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as http:
            yield http
