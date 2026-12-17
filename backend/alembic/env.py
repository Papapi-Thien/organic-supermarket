"""Cấu hình môi trường chạy migration Alembic đồng bộ với SQLAlchemy 2.x và psycopg."""

from __future__ import annotations

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, inspect, pool, text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings  # noqa: E402
from app.database import normalize_database_url  # noqa: E402
from app.models import (  # noqa: E402, F401
    AppMetadata,
    Base,
    Lot,
    PasswordResetToken,
    Product,
    User,
    UserSession,
)

OFFLINE_FALLBACK_URL = "postgresql+psycopg://offline:offline@localhost:5432/postgres"

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_database_url() -> str:
    """Đọc và chuẩn hóa DATABASE_URL từ Settings, đồng thời đồng bộ vào config Alembic."""
    settings = get_settings()
    raw_url = settings.DATABASE_URL.strip()
    if not raw_url:
        return ""
    resolved_url = normalize_database_url(raw_url)
    # Chỉ escape % -> %% khi ghi vào ConfigParser của Alembic.
    config.set_main_option("sqlalchemy.url", resolved_url.replace("%", "%%"))
    return resolved_url


def run_migrations_offline() -> None:
    """Sinh mã SQL migration ở chế độ offline mà không mở kết nối CSDL thật."""
    resolved_url = _resolve_database_url()
    if not resolved_url or resolved_url.startswith("sqlite://"):
        offline_url = OFFLINE_FALLBACK_URL
    else:
        offline_url = resolved_url

    context.configure(
        url=offline_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Chạy migration trực tiếp lên cơ sở dữ liệu bằng SQLAlchemy đồng bộ."""
    resolved_url = _resolve_database_url()
    if not resolved_url:
        raise RuntimeError(
            "Chưa cấu hình DATABASE_URL trong backend/.env để chạy migration trực tuyến."
        )

    connectable = create_engine(resolved_url, poolclass=pool.NullPool)
    try:
        with connectable.connect() as connection:
            if connection.dialect.name == "postgresql":
                if inspect(connection).has_table("alembic_version"):
                    connection.execute(
                        text(
                            "ALTER TABLE alembic_version "
                            "ALTER COLUMN version_num TYPE VARCHAR(128)"
                        )
                    )
                else:
                    connection.execute(
                        text(
                            "CREATE TABLE alembic_version ("
                            "version_num VARCHAR(128) NOT NULL, "
                            "CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num))"
                        )
                    )
                connection.commit()

            context.configure(connection=connection, target_metadata=target_metadata)

            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
