import pytest

from app.core.config import Settings


def test_postgres_urls_are_normalized() -> None:
    settings = Settings(
        app_env="test",
        database_url="postgres://user:pass@host:5432/db",
        database_direct_url="postgresql://user:pass@host:5432/db",
    )

    assert settings.database_url == "postgresql+asyncpg://user:pass@host:5432/db"
    assert settings.database_direct_url == "postgresql+asyncpg://user:pass@host:5432/db"


def test_already_normalized_url_is_untouched() -> None:
    url = "postgresql+asyncpg://user:pass@host:5432/db"
    settings = Settings(app_env="test", database_url=url)
    assert settings.database_url == url


def test_cors_origins_are_split_and_trimmed() -> None:
    settings = Settings(
        app_env="test",
        api_cors_origins="http://localhost:3000, https://rolefizz.app ,",
    )

    assert settings.cors_origins == ["http://localhost:3000", "https://rolefizz.app"]


def test_jwks_url_is_derived_from_supabase_url() -> None:
    settings = Settings(app_env="test", supabase_url="https://project.supabase.co/")
    assert settings.jwks_url == "https://project.supabase.co/auth/v1/.well-known/jwks.json"


def test_docs_are_disabled_in_production() -> None:
    assert Settings(app_env="local").docs_enabled is True
    assert Settings(app_env="staging").docs_enabled is True
    assert Settings(app_env="production").docs_enabled is False


def test_test_environment_skips_runtime_validation() -> None:
    Settings(app_env="test").validate_for_runtime()


def test_local_requires_database_url() -> None:
    with pytest.raises(ValueError, match="DATABASE_URL"):
        Settings(app_env="local", database_url="").validate_for_runtime()


def test_local_requires_some_jwt_signing_material() -> None:
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        Settings(
            app_env="local",
            database_url="postgresql+asyncpg://user@localhost/db",
            supabase_url="",
            supabase_jwt_secret="",
        ).validate_for_runtime()


def test_local_accepts_shared_secret() -> None:
    Settings(
        app_env="local",
        database_url="postgresql+asyncpg://user@localhost/db",
        supabase_jwt_secret="secret",
    ).validate_for_runtime()


def test_staging_requires_supabase_url_even_with_secret() -> None:
    with pytest.raises(ValueError, match="SUPABASE_URL"):
        Settings(
            app_env="staging",
            database_url="postgresql+asyncpg://user@localhost/db",
            supabase_jwt_secret="secret",
            supabase_url="",
        ).validate_for_runtime()
