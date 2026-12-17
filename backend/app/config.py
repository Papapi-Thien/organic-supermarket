"""Đọc và kiểm tra cấu hình môi trường tập trung cho backend FastAPI."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated, Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
from pydantic_settings.sources import ENV_FILE_SENTINEL, DotenvType

DEFAULT_DEV_JWT_SECRET = "dev-only-change-me-at-least-32-chars-secret"
PRODUCTION_ENV_VALUES = frozenset({"prod", "production"})


class Settings(BaseSettings):
    """Cấu hình ứng dụng đọc từ biến môi trường và tệp .env."""

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file_encoding="utf-8",
        hide_input_in_errors=True,
    )

    APP_NAME: str = "organic-store-backend"
    ENVIRONMENT: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    DATABASE_URL: str = Field(default="", repr=False)
    DB_POOL_SIZE: int = Field(default=5, ge=1)
    DB_MAX_OVERFLOW: int = Field(default=5, ge=0)
    JWT_SECRET: str = Field(default=DEFAULT_DEV_JWT_SECRET, repr=False)
    JWT_ALGORITHM: str = "HS256"
    SESSION_IDLE_MINUTES: int = Field(default=180, ge=1)
    SESSION_ABSOLUTE_HOURS: int = Field(default=12, ge=1)
    SESSION_TOUCH_INTERVAL_SECONDS: int = Field(default=60, ge=0)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=1)
    PASSWORD_RESET_MIN_INTERVAL_SECONDS: int = Field(default=60, ge=0)
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    SCHEDULER_ENABLED: bool = False
    APP_TIMEZONE: str = "Asia/Ho_Chi_Minh"
    ALERT_CRON_HOUR: int = Field(default=7, ge=0, le=23)
    ALERT_CRON_MINUTE: int = Field(default=0, ge=0, le=59)
    EMAIL_PROVIDER: str = "none"
    EMAIL_API_URL: str = ""
    EMAIL_API_KEY: str = Field(default="", repr=False)
    EMAIL_FROM: str = ""
    EMAIL_ALERT_TO: str = ""
    EMAIL_TIMEOUT_SECONDS: float = Field(default=10.0, gt=0)
    AI_BASE_URL: str = "https://openrouter.ai/api/v1"
    AI_API_KEY: str = Field(default="", repr=False)
    AI_MODEL: str = "google/gemini-2.5-flash"
    AI_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0)

    def __init__(
        self,
        _env_file: DotenvType | None = ENV_FILE_SENTINEL,
        **values: Any,
    ) -> None:
        if _env_file is ENV_FILE_SENTINEL:
            env_override = os.environ.get("STARTER_ENV_FILE")
            if env_override is not None:
                _env_file = env_override if env_override.strip() else None
            else:
                _env_file = Path(__file__).resolve().parents[1] / ".env"
        super().__init__(_env_file=_env_file, **values)

    @property
    def is_production(self) -> bool:
        """Kiểm tra xem ứng dụng có đang chạy ở môi trường production hay không."""
        return self.ENVIRONMENT.strip().lower() in PRODUCTION_ENV_VALUES

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> list[str]:
        """Chấp nhận cả mảng JSON lẫn chuỗi phân tách bằng dấu phẩy."""
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError("CORS_ORIGINS phải là mảng JSON hợp lệ.") from exc
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS dạng JSON phải là một danh sách.")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [item.strip() for item in raw.split(",") if item.strip()]
        if isinstance(value, (list, tuple)):
            return [str(item).strip() for item in value if str(item).strip()]
        raise ValueError("CORS_ORIGINS phải là danh sách JSON hoặc chuỗi phân tách dấu phẩy.")

    @field_validator("APP_TIMEZONE")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        """Xác thực tên múi giờ theo chuẩn IANA."""
        tz_name = value.strip()
        if not tz_name:
            raise ValueError("APP_TIMEZONE không được để trống.")
        try:
            ZoneInfo(tz_name)
        except (ZoneInfoNotFoundError, KeyError, ValueError) as exc:
            raise ValueError(f"Múi giờ IANA không hợp lệ: {tz_name}") from exc
        return tz_name

    @field_validator("EMAIL_PROVIDER")
    @classmethod
    def normalize_email_provider(cls, value: str) -> str:
        """Chuẩn hóa tên nhà cung cấp email về chữ thường."""
        cleaned = value.strip().lower()
        return cleaned or "none"

    @model_validator(mode="after")
    def validate_production_guardrails(self) -> Settings:
        """Chặn cấu hình không an toàn khi chạy ở môi trường production."""
        if self.is_production:
            if "*" in self.CORS_ORIGINS:
                raise ValueError(
                    "Môi trường production không được phép mở CORS_ORIGINS với '*'."
                )
            if len(self.JWT_SECRET) < 32 or not self.JWT_SECRET.strip():
                raise ValueError(
                    "JWT_SECRET trong môi trường production phải có ít nhất 32 ký tự."
                )
            if self.JWT_SECRET == DEFAULT_DEV_JWT_SECRET:
                raise ValueError(
                    "Phải thay đổi JWT_SECRET mặc định trước khi chạy môi trường production."
                )
        return self


def get_settings() -> Settings:
    """Trả về đối tượng Settings mới để luôn phản ánh thay đổi biến môi trường."""
    return Settings()


def reset_settings_cache() -> None:
    """Giữ hàm dọn cache cấu hình để dùng đồng nhất trong kiểm thử."""
    return None
