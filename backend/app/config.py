"""Central application configuration.

Every secret comes from the environment (or a local .env file). The only
built-in JWT secret exists so that `uvicorn app.main:app` works during local
development; production startup fails fast if it has not been replaced.
"""

from __future__ import annotations

import json
import logging
import os
from functools import lru_cache
from typing import Annotated, Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

logger = logging.getLogger(__name__)

DEV_JWT_SECRET = "dev-only-insecure-jwt-secret-replace-me"
API_PREFIX = "/api"


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application -----------------------------------------------------
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    API_VERSION: str = "1.0.0"

    # --- Legacy SQL migrations ------------------------------------------
    DATABASE_URL: str = "sqlite:///./famdrive.db"

    # --- Authentication --------------------------------------------------
    JWT_SECRET: str = DEV_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    FIREBASE_PROJECT_ID: str = ""
    FIREBASE_SERVICE_ACCOUNT_FILE: str = ""
    FIREBASE_SERVICE_ACCOUNT_JSON: str = ""
    PASSWORD_RESET_EXPIRE_MINUTES: int = 60
    INVITATION_EXPIRE_DAYS: int = 7

    # --- Storage ---------------------------------------------------------
    STORAGE_BACKEND: Literal["local", "sftp", "ftps", "ftp", "http"] = "local"
    LOCAL_STORAGE_PATH: str = "./storage"
    FTP_HOST: str = "localhost"
    FTP_PORT: int = 21
    FTP_USERNAME: str = ""
    FTP_PASSWORD: str = ""
    FTP_PROTOCOL: str = "sftp"
    FTP_ROOT_DIRECTORY: str = "/"
    SFTP_PORT: int = 22
    SFTP_TIMEOUT_SECONDS: int = 20
    FTP_TIMEOUT_SECONDS: int = 120
    SFTP_AUTO_ADD_HOST_KEY: bool = False
    ALLOW_UNENCRYPTED_FTP: bool = False
    HTTP_STORAGE_URL: str = ""
    HTTP_STORAGE_TOKEN: str = ""
    HTTP_STORAGE_TIMEOUT_SECONDS: int = 120
    MAX_UPLOAD_SIZE_MB: int = 2048

    # --- Quotas (0 = unlimited) ------------------------------------------
    USER_STORAGE_LIMIT_BYTES: int = 0
    SHARED_STORAGE_LIMIT_BYTES: int = 0

    # --- Email -----------------------------------------------------------
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_USE_TLS: bool = True
    EMAIL_VERIFICATION_REQUIRED: bool = False

    # --- HTTP ------------------------------------------------------------
    ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost",
        "http://localhost:3000",
        "http://127.0.0.1:8000",
        "http://10.0.2.2:8000",
    ]
    RATE_LIMIT_ENABLED: bool = True
    LOGIN_RATE_LIMIT: str = "20/minute"
    REGISTER_RATE_LIMIT: str = "10/minute"
    FORGOT_PASSWORD_RATE_LIMIT: str = "10/minute"

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept either a JSON list or a comma separated string."""
        if isinstance(value, str):
            stripped = value.strip()
            if stripped.startswith("["):
                return json.loads(stripped)
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @field_validator("MAX_UPLOAD_SIZE_MB")
    @classmethod
    def _positive_upload_limit(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MAX_UPLOAD_SIZE_MB must be at least 1")
        return value

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> "Settings":
        is_production = self.APP_ENV.strip().lower() in {"production", "prod"}
        using_default_secret = self.JWT_SECRET == DEV_JWT_SECRET or not self.JWT_SECRET.strip()
        if is_production and using_default_secret:
            raise ValueError(
                "JWT_SECRET must be set to a strong, unique value when APP_ENV=production"
            )
        if using_default_secret:
            logger.warning(
                "JWT_SECRET is using the development default. Set JWT_SECRET before deployment."
            )
        has_service_account_file = bool(self.FIREBASE_SERVICE_ACCOUNT_FILE.strip())
        has_service_account_json = bool(self.FIREBASE_SERVICE_ACCOUNT_JSON.strip())
        if has_service_account_file and has_service_account_json:
            raise ValueError(
                "Set only one of FIREBASE_SERVICE_ACCOUNT_FILE or "
                "FIREBASE_SERVICE_ACCOUNT_JSON"
            )
        if is_production and not self.FIREBASE_PROJECT_ID.strip():
            raise ValueError("FIREBASE_PROJECT_ID must be set in production")
        if is_production and not (
            has_service_account_file or has_service_account_json
        ):
            raise ValueError("A Firebase service-account credential must be set in production")

        if self.STORAGE_BACKEND == "ftp" and not self.ALLOW_UNENCRYPTED_FTP:
            raise ValueError(
                "STORAGE_BACKEND=ftp requires ALLOW_UNENCRYPTED_FTP=true. "
                "FTP transfers credentials and files in clear text; prefer sftp or ftps."
            )
        return self

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    """Return a process-wide Settings instance (env changes need a restart)."""
    return Settings()


settings = get_settings()

# Keep the runtime from accidentally logging credentials if someone inspects
# the environment through a debug endpoint in the future.
_SECRET_ENV_NAMES = frozenset(
    {
        "JWT_SECRET",
        "FIREBASE_SERVICE_ACCOUNT_JSON",
        "FTP_PASSWORD",
        "SMTP_PASSWORD",
    }
)


def public_environment_summary() -> dict[str, str]:
    """Return a sanitised environment summary safe for diagnostics."""
    return {
        "app_env": os.getenv("APP_ENV", settings.APP_ENV),
        "storage_backend": settings.STORAGE_BACKEND,
        "metadata_store": "cloud_firestore",
    }
