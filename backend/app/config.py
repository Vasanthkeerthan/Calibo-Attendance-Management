from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from urllib.parse import urlsplit

from pydantic import Field, model_validator
from sqlalchemy.engine import make_url
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables or .env."""

    app_name: str = "Calibo AI Academy - Attendance & Leave Tracking System"
    app_env: Literal["production", "development", "test"] = "production"
    database_url: str = Field(repr=False)
    jwt_secret_key: str = Field(min_length=32, repr=False)
    jwt_algorithm: Literal["HS256"] = "HS256"
    access_token_expire_minutes: int = Field(60, ge=1, le=720)
    reset_token_expire_minutes: int = Field(15, ge=1, le=60)
    cors_origins: str = ""
    # Legacy development calendar until the academy confirms its schedule.
    non_working_weekdays: frozenset[int] = frozenset({6})
    academy_timezone: str = "Asia/Kolkata"

    @model_validator(mode="after")
    def validate_security(self):
        if not self.non_working_weekdays <= set(range(7)) or len(self.non_working_weekdays) == 7:
            raise ValueError("Configure weekday numbers 0 to 6 with at least one working day")
        try:
            ZoneInfo(self.academy_timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown academy timezone") from exc
        key = self.jwt_secret_key
        if len(set(key)) < 12 or any(x in key.lower() for x in ("change", "example", "replace", "your-", "secret", "<")):
            raise ValueError("Configure a fresh random JWT signing key")
        url = make_url(self.database_url)
        if self.app_env == "production":
            password = url.password or ""
            if (url.get_backend_name() != "mysql" or not url.database or not url.host
                    or not url.username or url.username.lower() == "root" or len(password) < 16
                    or any(x in password.lower() for x in ("password", "replace", "example", "<"))):
                raise ValueError("Configure dedicated production MySQL credentials")
            if self.access_token_expire_minutes > 60:
                raise ValueError("Production sessions must expire within 60 minutes")
        for origin in self.cors_origin_list:
            parsed = urlsplit(origin)
            if (not parsed.hostname or "*" in origin or parsed.username or parsed.path
                    or parsed.query or parsed.fragment or parsed.scheme not in ("http", "https")
                    or (parsed.scheme != "https" and (self.app_env == "production"
                        or parsed.hostname not in ("localhost", "127.0.0.1", "::1")))):
                raise ValueError("Use explicit trusted CORS origins")
        return self

    upload_dir: str = "uploads"

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(__file__).resolve().parent.parent / self.upload_dir
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    return Settings()
