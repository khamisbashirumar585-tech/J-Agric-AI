from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]

INSECURE_SECRETS = {"", "change-me-for-production", "replace-with-a-long-random-secret"}


def normalize_database_url(url: str) -> str:
    """Accept the URL styles hosting providers hand out and force the psycopg 3 driver.

    Render, Neon, Supabase and Heroku-style hosts give ``postgres://`` or
    ``postgresql://`` URLs. SQLAlchemy needs ``postgresql+psycopg://`` to use the
    psycopg 3 driver that this project installs.
    """
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


class Settings(BaseSettings):
    app_name: str = "J-AGRIC AI"
    app_env: str = "development"
    secret_key: str = "change-me-for-production"
    access_token_expire_minutes: int = 60
    database_url: str = "postgresql+psycopg://jagric:change-this-password@localhost:5432/jagric_ai"
    allowed_origins: str = "http://localhost:5173"
    rate_limit_per_minute: int = 60
    auth_rate_limit_per_minute: int = 10
    track_rate_limit_per_minute: int = 30
    ai_rate_limit_per_minute: int = 20
    # Set true when the API runs behind a reverse proxy (Render, Railway, Fly, ...)
    # so the real client IP is read from X-Forwarded-For for rate limiting and audit logs.
    trust_proxy: bool = False

    # AI assistant
    ai_provider: str = "stub"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    ai_daily_message_limit: int = 50

    # Complaint attachments
    max_attachment_bytes: int = 5 * 1024 * 1024
    max_attachments_per_complaint: int = 5

    # Folder holding the built website. When set, this one service serves both the website
    # and the API (the API lives under /api). Leave empty to run the API on its own.
    frontend_dir: str = ""

    # First-run super administrator. Created only when no super administrator exists.
    bootstrap_admin_phone: str = ""
    bootstrap_admin_password: str = ""
    bootstrap_admin_name: str = "Platform Administrator"

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def allowed_origin_list(self) -> list[str]:
        return [origin.strip().rstrip("/") for origin in self.allowed_origins.split(",") if origin.strip()]


settings = Settings()
