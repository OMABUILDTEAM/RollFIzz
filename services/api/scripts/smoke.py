"""Smoke-test a running API instance end to end.

Usage:
    uv run python scripts/smoke.py --base-url http://127.0.0.1:8000

Exits non-zero on the first failed check so CI or a local script can gate on it.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
import jwt

DEFAULT_SECRET = "rolefizz-local-dev-secret-change-me"
STUDENT_ID = UUID("00000000-0000-0000-0000-000000000001")
ADMIN_ID = UUID("00000000-0000-0000-0000-000000000003")


def _token(user_id: UUID, secret: str) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "aud": "authenticated",
            "role": "authenticated",
            "iat": now,
            "exp": now + timedelta(minutes=10),
            "email": f"{user_id}@rolefizz.local",
        },
        secret,
        algorithm="HS256",
    )


def _check(name: str, response: httpx.Response, expected: int) -> None:
    if response.status_code != expected:
        print(f"FAIL {name}: expected {expected}, got {response.status_code}")
        print(response.text)
        raise SystemExit(1)
    print(f"PASS {name} ({response.status_code})")


def main() -> None:
    parser = argparse.ArgumentParser(description="RoleFizz API smoke test")
    parser.add_argument(
        "--base-url",
        default=os.getenv("API_BASE_URL", "http://127.0.0.1:8000"),
    )
    args = parser.parse_args()
    secret = os.getenv("SUPABASE_JWT_SECRET", DEFAULT_SECRET)

    with httpx.Client(base_url=args.base_url, timeout=10) as client:
        health = client.get("/healthz")
        _check("healthz", health, 200)
        if health.json().get("status") != "ok":
            raise SystemExit(f"FAIL healthz payload: {health.text}")

        ready = client.get("/readyz")
        _check("readyz", ready, 200)
        if ready.json().get("checks", {}).get("database") != "up":
            raise SystemExit(f"FAIL readyz payload: {ready.text}")

        _check("me without token", client.get("/api/v1/me"), 401)

        student = {"Authorization": f"Bearer {_token(STUDENT_ID, secret)}"}
        me = client.get("/api/v1/me", headers=student)
        _check("me as student", me, 200)
        if me.json().get("role") != "student":
            raise SystemExit(f"FAIL student role: {me.text}")

        _check(
            "student blocked from admin",
            client.get("/api/v1/admin/whoami", headers=student),
            403,
        )

        admin = {"Authorization": f"Bearer {_token(ADMIN_ID, secret)}"}
        _check("admin allowed", client.get("/api/v1/admin/whoami", headers=admin), 200)

        missing = client.get("/api/v1/me", headers={"X-Request-ID": "req_smoke"})
        if missing.headers.get("X-Request-ID") != "req_smoke":
            raise SystemExit("FAIL request id header was not echoed")

    print("Smoke test passed.")


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPError as exc:
        print(f"FAIL transport error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
