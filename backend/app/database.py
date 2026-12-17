"""Khởi tạo kết nối SQLAlchemy 2.x đồng bộ với driver psycopg v3."""

from __future__ import annotations

import threading
from collections.abc import Generator
from pathlib import Path

from fastapi import Depends, HTTPException
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session

from app.config import Settings, get_settings

_engine_cache: dict[str, Engine] = {}
_local_dev_init_lock = threading.Lock()
_initialized_local_db_paths: set[str] = set()


def get_local_dev_sqlite_path() -> Path:
    """Đường dẫn tệp SQLite cục bộ dùng tạm trong giai đoạn development khi DATABASE_URL trống."""
    return Path(__file__).resolve().parents[2] / "temp" / "local_dev.sqlite3"


def normalize_database_url(url: str) -> str:
    """Chuẩn hóa chuỗi kết nối CSDL sang driver đồng bộ psycopg hoặc sqlite."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("Chưa cấu hình DATABASE_URL.")
    if "asyncpg" in cleaned.lower():
        raise ValueError("Hệ thống chỉ dùng driver đồng bộ psycopg, không hỗ trợ asyncpg.")
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    if cleaned.startswith("postgresql+psycopg://") or cleaned.startswith("sqlite://"):
        return cleaned
    raise ValueError(
        "Định dạng DATABASE_URL không hợp lệ. Chỉ chấp nhận postgresql+psycopg://, "
        "postgresql://, postgres:// hoặc sqlite://."
    )


def _enable_sqlite_foreign_keys(dbapi_connection: object, _connection_record: object) -> None:
    """Bật kiểm tra khóa ngoại PRAGMA foreign_keys=ON trên mọi kết nối SQLite."""
    cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def get_engine(database_url: str | None = None) -> Engine:
    """Tạo hoặc lấy lại SQLAlchemy Engine đồng bộ theo URL đã chuẩn hóa."""
    settings = get_settings()
    raw_url = settings.DATABASE_URL if database_url is None else database_url
    normalized_url = normalize_database_url(raw_url)

    cached_engine = _engine_cache.get(normalized_url)
    if cached_engine is not None:
        return cached_engine

    if normalized_url.startswith("postgresql+psycopg://"):
        engine = create_engine(
            normalized_url,
            pool_size=settings.DB_POOL_SIZE,
            max_overflow=settings.DB_MAX_OVERFLOW,
            pool_pre_ping=True,
        )
    else:
        engine = create_engine(
            normalized_url,
            connect_args={"check_same_thread": False},
        )
        event.listen(engine, "connect", _enable_sqlite_foreign_keys)

    _engine_cache[normalized_url] = engine
    return engine


def reset_engine_cache() -> None:
    """Đóng và xóa toàn bộ SQLAlchemy Engine đang lưu trong bộ đệm."""
    with _local_dev_init_lock:
        for engine in _engine_cache.values():
            engine.dispose()
        _engine_cache.clear()
        _initialized_local_db_paths.clear()


def _ensure_local_dev_database(db_path: Path, timezone_name: str) -> Engine:
    """Khởi tạo bảng và nạp dữ liệu mẫu an toàn đa luồng cho tệp SQLite cục bộ."""
    from app.models import Base  # noqa: PLC0415
    from app.services.seed_service import seed_sample_inventory_if_empty  # noqa: PLC0415
    from app.services.user_service import seed_sample_users_if_empty  # noqa: PLC0415

    resolved_path = db_path.resolve()
    path_key = resolved_path.as_posix()
    sqlite_url = f"sqlite:///{path_key}"

    with _local_dev_init_lock:
        if path_key in _initialized_local_db_paths and not resolved_path.is_file():
            stale_engine = _engine_cache.pop(sqlite_url, None)
            if stale_engine is not None:
                stale_engine.dispose()
            _initialized_local_db_paths.discard(path_key)

        if path_key not in _initialized_local_db_paths:
            resolved_path.parent.mkdir(parents=True, exist_ok=True)
            engine = get_engine(sqlite_url)
            Base.metadata.create_all(bind=engine)
            with Session(bind=engine, autoflush=False, autocommit=False) as seed_db:
                seed_sample_inventory_if_empty(seed_db, timezone_name=timezone_name)
                seed_sample_users_if_empty(seed_db)
            _initialized_local_db_paths.add(path_key)
            return engine

        return get_engine(sqlite_url)


def get_db(settings: Settings = Depends(get_settings)) -> Generator[Session, None, None]:
    """Mở phiên làm việc SQLAlchemy đồng bộ cho mỗi yêu cầu HTTP."""
    if not settings.DATABASE_URL.strip():
        raise HTTPException(
            status_code=503,
            detail="Chưa cấu hình kết nối cơ sở dữ liệu.",
        )

    engine = get_engine(settings.DATABASE_URL)
    db = Session(bind=engine, autoflush=False, autocommit=False)
    try:
        yield db
    finally:
        db.close()


def get_inventory_db(
    settings: Settings = Depends(get_settings),
) -> Generator[Session, None, None]:
    """Mở phiên CSDL cho phân hệ lô hàng, chỉ fallback SQLite ở development."""
    if settings.DATABASE_URL.strip():
        engine = get_engine(settings.DATABASE_URL)
    elif settings.ENVIRONMENT.strip().lower() == "development":
        engine = _ensure_local_dev_database(
            get_local_dev_sqlite_path(),
            timezone_name=settings.APP_TIMEZONE,
        )
    else:
        raise HTTPException(
            status_code=503,
            detail="Chưa cấu hình kết nối cơ sở dữ liệu.",
        )

    db = Session(bind=engine, autoflush=False, autocommit=False)
    try:
        yield db
    finally:
        db.close()
