"""Cấu hình dùng chung và cách ly môi trường cho bộ kiểm thử hộp đen."""

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
REPO_ROOT = BACKEND_DIR.parent

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

if "_starter_original_env_db_url" not in sys.__dict__:
    ORIGINAL_ENV_DATABASE_URL: str = os.environ.get("DATABASE_URL", "")
    sys.__dict__["_starter_original_env_db_url"] = ORIGINAL_ENV_DATABASE_URL
else:
    ORIGINAL_ENV_DATABASE_URL = sys.__dict__["_starter_original_env_db_url"]

ISOLATED_ENV_KEYS: tuple[str, ...] = (
    "APP_NAME",
    "ENVIRONMENT",
    "API_V1_PREFIX",
    "CORS_ORIGINS",
    "DATABASE_URL",
    "DB_POOL_SIZE",
    "DB_MAX_OVERFLOW",
    "JWT_SECRET",
    "JWT_ALGORITHM",
    "SESSION_IDLE_MINUTES",
    "SESSION_ABSOLUTE_HOURS",
    "SESSION_TOUCH_INTERVAL_SECONDS",
    "PASSWORD_RESET_EXPIRE_MINUTES",
    "PASSWORD_RESET_MIN_INTERVAL_SECONDS",
    "FRONTEND_BASE_URL",
    "SCHEDULER_ENABLED",
    "APP_TIMEZONE",
    "ALERT_CRON_HOUR",
    "ALERT_CRON_MINUTE",
    "EMAIL_PROVIDER",
    "EMAIL_API_URL",
    "EMAIL_API_KEY",
    "EMAIL_FROM",
    "EMAIL_ALERT_TO",
    "EMAIL_TIMEOUT_SECONDS",
    "AI_BASE_URL",
    "AI_API_KEY",
    "AI_MODEL",
    "AI_TIMEOUT_SECONDS",
)


@pytest.fixture(autouse=True)
def isolate_starter_environment(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Path]:
    """Cách ly biến môi trường và tệp .env mặc định cho từng ca kiểm thử."""
    empty_env_file = tmp_path / ".env.empty"
    empty_env_file.write_bytes(b"")
    monkeypatch.setenv("STARTER_ENV_FILE", str(empty_env_file))
    for key in ISOLATED_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)

    from app.config import reset_settings_cache
    from app.database import reset_engine_cache

    reset_settings_cache()
    reset_engine_cache()
    try:
        yield empty_env_file
    finally:
        reset_settings_cache()
        reset_engine_cache()
