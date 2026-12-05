from functools import lru_cache
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "test", "staging", "production"]


class Settings(BaseSettings):
    """Runtime configuration. Fails fast when required values are missing."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Environment = "local"
    app_version: str = "0.1.0"
    log_level: str = "INFO"

    # Comma-separated in env, exposed as a list through `cors_origins`.
    api_cors_origins: str = "http://localhost:3000"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""

    database_url: str = ""
    database_direct_url: str = ""

    storage_bucket_resumes: str = "resumes"
    slot_hold_minutes: int = 10
    seed_default_password: str = ""

    @field_validator("database_url", "database_direct_url", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value: object) -> object:
        if not isinstance(value, str) or not value:
            return value
        if value.startswith("postgres://"):
            return "postgresql+asyncpg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+asyncpg://" + value[len("postgresql://") :]
        return value

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]

    @property
    def jwks_url(self) -> str:
        return f"{self.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"

    @property
    def docs_enabled(self) -> bool:
        return self.app_env != "production"

    def validate_for_runtime(self) -> None:
        """Raise a readable error instead of failing later on a request."""
        if self.app_env == "test":
            return
        if not self.database_url:
            raise ValueError("DATABASE_URL is required (Supabase pooler or local pgserver URL).")
        if not self.supabase_jwt_secret and not self.supabase_url:
            raise ValueError(
                "Set SUPABASE_URL (asymmetric JWTs) or SUPABASE_JWT_SECRET (local/legacy JWTs)."
            )
        if self.app_env in {"staging", "production"} and not self.supabase_url:
            raise ValueError("SUPABASE_URL is required outside local development.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
