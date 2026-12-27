"""Application settings loaded safely from local environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from typing import List, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    """Typed environment settings with secure defaults."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Karnatik Organics"
    app_env: str = Field(default="development")
    debug: bool = Field(default=False)

    database_url: str = Field(
        default="postgresql+psycopg://karnatik_user:change_me@127.0.0.1:5432/karnatik_organics"
    )
    secret_key: str = Field(
        default="dev-insecure-change-me-in-env-at-least-32-bytes-long-0001"
    )

    cookie_secure: bool = Field(default=False)
    cors_allowed_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080,http://127.0.0.1:8080"
    )
    public_base_url: str = Field(default="http://localhost:5173")

    upload_dir: str = Field(default=str(PROJECT_ROOT / "storage" / "products"))
    home_upload_dir: str = Field(default=str(PROJECT_ROOT / "storage" / "home"))
    max_upload_bytes: int = Field(default=5 * 1024 * 1024)
    max_banner_upload_bytes: int = Field(default=15 * 1024 * 1024)
    max_video_upload_bytes: int = Field(default=200 * 1024 * 1024)
    max_video_duration_seconds: int = Field(default=120)
    ffmpeg_timeout_seconds: int = Field(default=300)
    ffmpeg_path: str = Field(default="ffmpeg")
    ffprobe_path: str = Field(default="ffprobe")

    bootstrap_admin_email: str = Field(default="admin@karnatikorganics.local")
    bootstrap_admin_password: str = Field(default="")
    bootstrap_admin_name: str = Field(default="Business Owner")

    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from_email: str = Field(default="")
    smtp_use_tls: bool = Field(default=True)

    payment_gateway_enabled: bool = Field(default=False)
    payment_gateway_webhook_secret: str = Field(default="")
    # Explicit opt-in required for mock Razorpay payments (ALWAYS false in production)
    allow_mock_payments: bool = Field(default=False)

    # Razorpay Payment Gateway (empty keys run in safe mock mode)
    razorpay_key_id: str = Field(default="")
    razorpay_key_secret: str = Field(default="")
    razorpay_webhook_secret: str = Field(default="")

    # Shiprocket Shipping API (empty keys run in safe mock mode)
    shiprocket_api_email: str = Field(default="")
    shiprocket_api_password: str = Field(default="")
    shiprocket_webhook_token: str = Field(default="")

    session_customer_hours: int = Field(default=24)
    session_customer_remember_days: int = Field(default=14)
    session_admin_hours: int = Field(default=8)
    password_reset_minutes: int = Field(default=15)

    # Database connection pool & query timeout tuning (100k-user scale readiness)
    db_pool_size: int = Field(default=10, ge=1, le=100)
    db_max_overflow: int = Field(default=20, ge=0, le=200)
    db_pool_timeout_seconds: int = Field(default=15, ge=1, le=120)
    db_pool_recycle_seconds: int = Field(default=1800, ge=60, le=7200)
    db_statement_timeout_ms: int = Field(default=15000, ge=1000, le=120000)

    # Optional local Redis URL for cross-worker rate limits & public response caching
    redis_url: str = Field(default="")
    cache_ttl_public_seconds: int = Field(default=60, ge=5, le=3600)

    # Stability controls (request timeout, external media worker, disk readiness floor)
    request_timeout_seconds: int = Field(default=30, ge=5, le=300)
    external_media_worker: bool = Field(default=False)
    min_free_disk_mb: int = Field(default=512, ge=64, le=102400)

    # Mandatory admin TOTP 2FA (defaults to True in production when unset)
    require_admin_2fa: Optional[bool] = Field(default=None)

    @field_validator("app_env")
    @classmethod
    def normalize_env(cls, value: str) -> str:
        val = value.strip().lower()
        return val if val in {"development", "testing", "production"} else "production"

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.is_production:
            if (
                not self.secret_key
                or len(self.secret_key) < 32
                or self.secret_key.startswith("dev-insecure-")
                or "CHANGE_THIS" in self.secret_key
            ):
                raise ValueError(
                    "Production startup blocked: configure a strong random SECRET_KEY (min 32 chars)."
                )
            if "change_me" in self.database_url or "CHANGE_THIS" in self.database_url:
                raise ValueError(
                    "Production startup blocked: update DATABASE_URL with real credentials."
                )
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def admin_2fa_enforced(self) -> bool:
        if self.require_admin_2fa is not None:
            return bool(self.require_admin_2fa)
        return self.is_production

    @property
    def cors_origins_list(self) -> List[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_allowed_origins.split(",")
            if origin.strip()
        ]

    @property
    def resolved_upload_dir(self) -> Path:
        raw = Path(self.upload_dir)
        if raw.is_absolute():
            return raw.resolve()
        return (BASE_DIR / raw).resolve()

    @property
    def resolved_home_upload_dir(self) -> Path:
        raw = Path(self.home_upload_dir)
        if raw.is_absolute():
            return raw.resolve()
        return (BASE_DIR / raw).resolve()

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_host.strip() and self.smtp_from_email.strip())

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.razorpay_key_id.strip() and self.razorpay_key_secret.strip())

    @property
    def mock_payments_allowed(self) -> bool:
        """Allow mock payments only on explicit opt-in, never in production or on Vercel."""
        on_vercel = os.getenv("VERCEL", "").strip() == "1"
        return bool(self.allow_mock_payments and not self.is_production and not on_vercel)

    @property
    def shiprocket_configured(self) -> bool:
        return bool(self.shiprocket_api_email.strip() and self.shiprocket_api_password.strip())


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
