"""Local PostgreSQL lifecycle, migrations, and seed data.

Uses the portable PostgreSQL binaries in .localdb/pg16/pgsql (no Docker).
CI can bypass this by setting TEST_DATABASE_URL or DATABASE_URL.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import re
import subprocess
import sys
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import asyncpg
import jwt

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[1]
LOCAL_ROOT = REPO_ROOT / ".localdb"
PG_ROOT = LOCAL_ROOT / "pg16" / "pgsql"
PG_BIN = PG_ROOT / "bin"
PGDATA = LOCAL_ROOT / "pgdata"
PG_LOG = LOCAL_ROOT / "pg.log"
PG_ZIP = LOCAL_ROOT / "pg16.zip"
PG_PORT = int(os.getenv("LOCAL_PG_PORT", "55432"))
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"
AUTH_SHIM = API_ROOT / "tests" / "sql" / "00_auth_shim.sql"

DEV_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "rolefizz-local-dev-secret-change-me")

STUDENT_ID = UUID("00000000-0000-0000-0000-000000000001")
INTERVIEWER_ID = UUID("00000000-0000-0000-0000-000000000002")
ADMIN_ID = UUID("00000000-0000-0000-0000-000000000003")
COLLEGE_USER_ID = UUID("00000000-0000-0000-0000-000000000004")
COLLEGE_ID = UUID("00000000-0000-0000-0000-0000000000c0")


def _exe(name: str) -> Path:
    candidate = PG_BIN / (f"{name}.exe" if os.name == "nt" else name)
    if not candidate.exists():
        raise FileNotFoundError(
            f"{candidate} not found. Run `uv run python scripts/dev_db.py setup` "
            "to extract the portable PostgreSQL binaries, or set DATABASE_URL."
        )
    return candidate


def _run(
    args: list[str], *, check: bool = True, quiet: bool = False
) -> subprocess.CompletedProcess[str]:
    if quiet:
        result = subprocess.run(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
    else:
        result = subprocess.run(args, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(args)}\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )
    return result


def setup_binaries() -> None:
    """Extract the EnterpriseDB binaries zip if present."""
    if _has_binaries():
        print(f"PostgreSQL binaries already present at {PG_ROOT}")
        return
    if not PG_ZIP.exists():
        raise FileNotFoundError(
            f"{PG_ZIP} is missing. Download PostgreSQL 16 Windows binaries from "
            "https://www.enterprisedb.com/download-postgresql-binaries and save the "
            "zip to that path, or set DATABASE_URL to an existing Postgres instance."
        )
    LOCAL_ROOT.mkdir(parents=True, exist_ok=True)
    print(f"Extracting {PG_ZIP} ...")
    with zipfile.ZipFile(PG_ZIP) as archive:
        archive.extractall(LOCAL_ROOT / "pg16")
    if not _has_binaries():
        raise RuntimeError("extraction finished but pgsql/bin was not found")
    print(f"PostgreSQL binaries ready at {PG_ROOT}")


def _has_binaries() -> bool:
    return (PG_BIN / ("initdb.exe" if os.name == "nt" else "initdb")).exists()


def ensure_initialized() -> None:
    if (PGDATA / "PG_VERSION").exists():
        return
    PGDATA.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            str(_exe("initdb")),
            "-D",
            str(PGDATA),
            "-U",
            "postgres",
            "-A",
            "trust",
            "-E",
            "UTF8",
            "--locale=C",
        ]
    )
    print(f"Initialized PostgreSQL data directory at {PGDATA}")


def is_running() -> bool:
    if not (PGDATA / "PG_VERSION").exists():
        return False
    result = _run([str(_exe("pg_ctl")), "status", "-D", str(PGDATA)], check=False)
    return result.returncode == 0


def start() -> None:
    ensure_initialized()
    if is_running():
        print(f"PostgreSQL already running on port {PG_PORT}")
        return
    PG_LOG.parent.mkdir(parents=True, exist_ok=True)
    _run(
        [
            str(_exe("pg_ctl")),
            "start",
            "-D",
            str(PGDATA),
            "-l",
            str(PG_LOG),
            "-o",
            f"-p {PG_PORT} -h 127.0.0.1",
            "-w",
        ],
        quiet=True,
    )
    print(f"PostgreSQL started on 127.0.0.1:{PG_PORT} (log: {PG_LOG})")


def stop() -> None:
    if not is_running():
        print("PostgreSQL is not running")
        return
    _run([str(_exe("pg_ctl")), "stop", "-D", str(PGDATA), "-m", "fast", "-w"])
    print("PostgreSQL stopped")


def raw_url(database: str = "postgres") -> str:
    return f"postgresql://postgres@127.0.0.1:{PG_PORT}/{database}"


def database_url(database: str = "postgres") -> str:
    return f"postgresql+asyncpg://postgres@127.0.0.1:{PG_PORT}/{database}"


def _normalize_to_asyncpg(value: str) -> str:
    if value.startswith("postgresql+asyncpg://"):
        return value
    if value.startswith("postgresql://"):
        return "postgresql+asyncpg://" + value[len("postgresql://") :]
    if value.startswith("postgres://"):
        return "postgresql+asyncpg://" + value[len("postgres://") :]
    return value


def _raw(value: str) -> str:
    return value.replace("postgresql+asyncpg://", "postgresql://", 1)


async def ensure_database(name: str = "postgres", url: str | None = None) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("invalid database name")
    conn = await asyncpg.connect(_raw(url) if url else raw_url("postgres"))
    try:
        exists = await conn.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", name)
        if not exists:
            await conn.execute(f'CREATE DATABASE "{name}"')
            print(f"Created database {name}")
    finally:
        await conn.close()


async def reset_schema(url: str) -> None:
    conn = await asyncpg.connect(_raw(url))
    try:
        await conn.execute("DROP EXTENSION IF EXISTS btree_gist CASCADE")
        await conn.execute("DROP EXTENSION IF EXISTS pg_trgm CASCADE")
        await conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        await conn.execute("DROP SCHEMA IF EXISTS auth CASCADE")
        await conn.execute("CREATE SCHEMA public")
        print("Dropped public/auth schemas")
    finally:
        await conn.close()


async def apply_migrations(url: str) -> None:
    conn = await asyncpg.connect(_raw(url))
    try:
        auth_exists = await conn.fetchval("SELECT to_regclass('auth.users')")
        if auth_exists is None:
            await conn.execute(AUTH_SHIM.read_text(encoding="utf-8"))
            print("Applied local auth schema shim")

        await conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version text PRIMARY KEY,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        applied = {
            row["version"] for row in await conn.fetch("SELECT version FROM schema_migrations")
        }

        # The pytest suite rebuilds `public` from the migrations directly, which
        # drops this tracking table. If the schema already exists, treat every
        # migration as applied instead of replaying 0001 and failing on enums.
        if not applied and await conn.fetchval("SELECT to_regclass('public.profiles')"):
            names = [migration.name for migration in sorted(MIGRATIONS_DIR.glob("*.sql"))]
            await conn.executemany(
                "INSERT INTO schema_migrations (version) VALUES ($1) "
                "ON CONFLICT (version) DO NOTHING",
                [(name,) for name in names],
            )
            print(f"Recorded {len(names)} already-applied migrations as the baseline")
            return

        for migration in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if migration.name in applied:
                continue
            async with conn.transaction():
                await conn.execute(migration.read_text(encoding="utf-8"))
                await conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES ($1)",
                    migration.name,
                )
            print(f"Applied {migration.name}")
    finally:
        await conn.close()


async def seed(url: str) -> None:
    conn = await asyncpg.connect(_raw(url))
    try:
        await conn.execute(
            """
            INSERT INTO colleges (id, name, domain)
            VALUES ($1, $2, $3)
            ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name
            """,
            COLLEGE_ID,
            "Demo College",
            "demo.rolefizz.local",
        )

        users = [
            (STUDENT_ID, "priya@rolefizz.local", "student", "Priya Sharma", None),
            (INTERVIEWER_ID, "interviewer@rolefizz.local", "interviewer", "Arjun Mehta", None),
            (ADMIN_ID, "admin@rolefizz.local", "admin", "Admin User", None),
            (
                COLLEGE_USER_ID,
                "college@rolefizz.local",
                "college",
                "College Coordinator",
                COLLEGE_ID,
            ),
        ]
        for user_id, email, role, full_name, college_id in users:
            await conn.execute(
                """
                INSERT INTO auth.users (id, email, raw_app_meta_data, raw_user_meta_data)
                VALUES ($1, $2, $3::jsonb, $4::jsonb)
                ON CONFLICT (id) DO UPDATE
                SET email = EXCLUDED.email,
                    raw_app_meta_data = EXCLUDED.raw_app_meta_data,
                    raw_user_meta_data = EXCLUDED.raw_user_meta_data
                """,
                user_id,
                email,
                f'{{"role": "{role}"}}',
                f'{{"full_name": "{full_name}"}}',
            )
            await conn.execute(
                """
                UPDATE profiles
                SET role = $2::user_role,
                    full_name = $3,
                    email = $1,
                    college_id = $4
                WHERE id = $5
                """,
                email,
                role,
                full_name,
                college_id,
                user_id,
            )

        await conn.execute(
            """
            INSERT INTO export_allowances (student_id)
            VALUES ($1)
            ON CONFLICT (student_id) DO NOTHING
            """,
            STUDENT_ID,
        )
        print("Seeded demo users, college, and student export allowance")
    finally:
        await conn.close()


def mint_token(user_id: UUID, *, secret: str | None = None, expires_in_days: int = 7) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "role": "authenticated",
            "iat": now,
            "exp": now + timedelta(days=expires_in_days),
            "email": f"{user_id}@rolefizz.local",
        },
        secret or DEV_JWT_SECRET,
        algorithm="HS256",
    )


def print_handoff(url: str) -> None:
    print("\nEnvironment:")
    print(f"DATABASE_URL={url}")
    print(f"SUPABASE_JWT_SECRET={DEV_JWT_SECRET}")
    print("\nDev tokens (Authorization: Bearer <token>):")
    for label, user_id in [
        ("student", STUDENT_ID),
        ("interviewer", INTERVIEWER_ID),
        ("admin", ADMIN_ID),
        ("college", COLLEGE_USER_ID),
    ]:
        print(f"{label:11} {mint_token(user_id)}")


async def _init(url: str | None) -> None:
    target = url or database_url("postgres")
    if url is None:
        start()
        await ensure_database("postgres", target)
    await apply_migrations(target)
    await seed(target)
    print_handoff(target)


def main() -> None:
    parser = argparse.ArgumentParser(description="RoleFizz local database helper")
    parser.add_argument(
        "command",
        nargs="?",
        default="init",
        choices=["setup", "start", "stop", "init", "migrate", "seed", "reset", "url"],
    )
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL"))
    args = parser.parse_args()

    if args.command == "setup":
        setup_binaries()
    elif args.command == "start":
        start()
    elif args.command == "stop":
        stop()
    elif args.command == "url":
        print(database_url("postgres"))
    elif args.command == "migrate":
        if not args.database_url:
            start()
        asyncio.run(apply_migrations(args.database_url or database_url("postgres")))
    elif args.command == "seed":
        if not args.database_url:
            start()
        asyncio.run(seed(args.database_url or database_url("postgres")))
    elif args.command == "reset":
        if not args.database_url:
            start()
        asyncio.run(_reset(args.database_url or database_url("postgres")))
    else:
        asyncio.run(_init(args.database_url))


async def _reset(url: str) -> None:
    await reset_schema(url)
    await apply_migrations(url)
    await seed(url)
    print_handoff(url)


def seed_only() -> None:
    url = os.getenv("DATABASE_URL")
    if not url:
        start()
        url = database_url("postgres")
    asyncio.run(seed(url))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - CLI should print a clean error
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
