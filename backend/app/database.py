"""Khởi tạo kết nối SQLAlchemy 2.x đồng bộ với driver psycopg v3."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, HTTPException
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.config import Settings, get_settings

_engine_cache: dict[str, Engine] = {}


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

    _engine_cache[normalized_url] = engine
    return engine


def reset_engine_cache() -> None:
    """Đóng và xóa toàn bộ SQLAlchemy Engine đang lưu trong bộ đệm."""
    for engine in _engine_cache.values():
        engine.dispose()
    _engine_cache.clear()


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
