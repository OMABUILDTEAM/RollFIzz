"""Supabase JWT verification and the authenticated user model."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import AppError, unauthorized
from app.core.logging import get_logger

logger = get_logger(__name__)

ASYMMETRIC_ALGORITHMS = {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512"}


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    role: str
    email: str
    full_name: str | None
    college_id: UUID | None


class TokenVerifier:
    """Verifies Supabase access tokens.

    Supabase projects can sign JWTs with asymmetric keys (JWKS) or the legacy
    shared secret (HS256). Both are supported; HS256 is intended for local/test.
    """

    def __init__(self, settings: Settings) -> None:
        self._secret = settings.supabase_jwt_secret
        self._jwks: PyJWKClient | None = None
        if settings.supabase_url:
            self._jwks = PyJWKClient(settings.jwks_url, cache_keys=True, lifespan=300)

    def verify(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise unauthorized("Invalid authentication token") from exc

        algorithm = header.get("alg")
        if not isinstance(algorithm, str) or algorithm == "none":
            raise unauthorized("Invalid authentication token")

        key: Any
        if algorithm == "HS256":
            if not self._secret:
                raise unauthorized("Invalid authentication token")
            key = self._secret
        elif algorithm in ASYMMETRIC_ALGORITHMS:
            if self._jwks is None:
                raise unauthorized("Invalid authentication token")
            try:
                key = self._jwks.get_signing_key_from_jwt(token).key
            except Exception as exc:  # JWKS fetch/parse failure is not the caller's fault.
                logger.warning("jwks_unavailable", error=str(exc))
                raise AppError(
                    "auth_unavailable",
                    "Authentication is temporarily unavailable",
                    503,
                ) from exc
        else:
            raise unauthorized("Invalid authentication token")

        try:
            claims = jwt.decode(
                token,
                key,
                algorithms=[algorithm],
                audience="authenticated",
                leeway=30,
                options={"require": ["exp", "sub", "aud"]},
            )
        except jwt.PyJWTError as exc:
            raise unauthorized("Invalid authentication token") from exc

        if not claims.get("sub"):
            raise unauthorized("Invalid authentication token")
        return claims
