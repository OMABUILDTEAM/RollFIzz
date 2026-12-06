from datetime import timedelta

import jwt
import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import TokenVerifier
from tests import helpers


def _verifier() -> TokenVerifier:
    return TokenVerifier(
        Settings(
            app_env="test",
            supabase_jwt_secret=helpers.TEST_JWT_SECRET,
            supabase_url="",
        )
    )


def test_valid_token_returns_claims() -> None:
    token = helpers.mint_token(helpers.STUDENT_ID)
    claims = _verifier().verify(token)

    assert claims["sub"] == str(helpers.STUDENT_ID)
    assert claims["aud"] == "authenticated"


def test_expired_token_is_rejected() -> None:
    token = helpers.mint_token(helpers.STUDENT_ID, lifetime=timedelta(minutes=-5))

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401
    assert excinfo.value.headers["WWW-Authenticate"] == "Bearer"


def test_wrong_audience_is_rejected() -> None:
    token = helpers.mint_token(helpers.STUDENT_ID, audience="some-other-app")

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401


def test_wrong_secret_is_rejected() -> None:
    token = helpers.mint_token(
        helpers.STUDENT_ID, secret="a-different-secret-value-that-is-32-bytes"
    )

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401


def test_malformed_token_is_rejected() -> None:
    with pytest.raises(AppError) as excinfo:
        _verifier().verify("not-a-jwt")

    assert excinfo.value.status_code == 401


def test_unsigned_token_is_rejected() -> None:
    token = jwt.encode(
        {
            "sub": str(helpers.ADMIN_ID),
            "aud": "authenticated",
            "exp": 9999999999,
        },
        None,
        algorithm="none",
    )

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401


def test_asymmetric_token_without_jwks_is_rejected() -> None:
    import base64
    import json

    def encode_part(value: dict[str, object]) -> str:
        raw = json.dumps(value).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    token = ".".join(
        [
            encode_part({"alg": "RS256", "typ": "JWT"}),
            encode_part({"sub": str(helpers.ADMIN_ID), "aud": "authenticated", "exp": 9999999999}),
            "not-a-real-signature",
        ]
    )

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401


def test_hs256_without_secret_is_rejected() -> None:
    verifier = TokenVerifier(Settings(app_env="test", supabase_jwt_secret="", supabase_url=""))
    token = helpers.mint_token(helpers.STUDENT_ID)

    with pytest.raises(AppError) as excinfo:
        verifier.verify(token)

    assert excinfo.value.status_code == 401


def test_token_missing_subject_is_rejected() -> None:
    token = jwt.encode(
        {"aud": "authenticated", "exp": 9999999999},
        helpers.TEST_JWT_SECRET,
        algorithm="HS256",
    )

    with pytest.raises(AppError) as excinfo:
        _verifier().verify(token)

    assert excinfo.value.status_code == 401
