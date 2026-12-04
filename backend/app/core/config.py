from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "BuildWise AI"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/buildwise_ai"

    JWT_SECRET_KEY: str = "dev-insecure-change-me-before-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    BACKEND_CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # File Uploads & Persistent Object Storage
    UPLOAD_DIR: str = "uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    STORAGE_BACKEND: str = "local"  # local | s3
    S3_BUCKET: str = ""
    S3_REGION: str = "auto"
    S3_ENDPOINT_URL: str = ""
    S3_ACCESS_KEY_ID: str = Field(default="", repr=False)
    S3_SECRET_ACCESS_KEY: str = Field(default="", repr=False)
    S3_KEY_PREFIX: str = "site-photos"

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MIN: int = 30
    RATE_LIMIT_AI_PER_MIN: int = 30

    # Password Reset & SMTP Email Integration
    FRONTEND_APP_URL: str = "http://localhost:5173"
    PASSWORD_RESET_EXPIRE_MINUTES: int = 20
    PASSWORD_RESET_COOLDOWN_SECONDS: int = 30
    PASSWORD_RESET_MAX_REQUESTS_WINDOW: int = 5
    PASSWORD_RESET_WINDOW_MINUTES: int = 15
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = Field(default="", repr=False)
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "BuildWise AI"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    # AI Assistant (Module 4)
    LLM_PROVIDER: str = "gemini"
    LLM_API_KEY: str = Field(default="", repr=False)
    GEMINI_API_KEY: str = Field(default="", repr=False)
    GOOGLE_API_KEY: str = Field(default="", repr=False)
    LLM_MODEL: str = "gemini-2.5-flash"
    LLM_BASE_URL: str = ""

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        raw = str(value or "").strip()
        if raw.startswith("postgres://"):
            return "postgresql+psycopg://" + raw[len("postgres://") :]
        if raw.startswith("postgresql://"):
            return "postgresql+psycopg://" + raw[len("postgresql://") :]
        return raw

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower().strip() == "production"

    @property
    def is_smtp_configured(self) -> bool:
        return bool(self.SMTP_HOST.strip() and self.SMTP_FROM_EMAIL.strip())

    @property
    def is_storage_configured(self) -> bool:
        backend = self.STORAGE_BACKEND.lower().strip()
        if backend == "s3":
            return bool(
                self.S3_BUCKET.strip()
                and self.S3_ACCESS_KEY_ID.strip()
                and self.S3_SECRET_ACCESS_KEY.strip()
            )
        return backend == "local"

    @property
    def effective_llm_api_key(self) -> str:
        return (self.LLM_API_KEY or self.GEMINI_API_KEY or self.GOOGLE_API_KEY).strip()

    @property
    def has_placeholder_db_password(self) -> bool:
        return "YOUR_PASSWORD" in self.DATABASE_URL

    @property
    def has_secure_jwt_secret(self) -> bool:
        return (
            len(self.JWT_SECRET_KEY.strip()) >= 32
            and not self.JWT_SECRET_KEY.startswith("dev-insecure")
            and "replace-with" not in self.JWT_SECRET_KEY
        )

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.BACKEND_CORS_ORIGINS.split(",")
            if origin.strip()
        ]
        frontend_origin = self.FRONTEND_APP_URL.strip().rstrip("/")
        if frontend_origin and frontend_origin.startswith(("http://", "https://")) and frontend_origin not in origins:
            origins.append(frontend_origin)
        return origins

    @property
    def upload_path(self) -> Path:
        path = Path(self.UPLOAD_DIR)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
