"""Bảng siêu dữ liệu khởi tạo dùng để xác minh mẫu CHECK và RLS của Alembic."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AppMetadata(Base):
    """Lưu thông tin phiên bản lược đồ khởi tạo của ứng dụng backend."""

    __tablename__ = "app_metadata"
    __table_args__ = (
        CheckConstraint(
            "schema_version >= 1",
            name="ck_app_metadata_schema_version_positive",
        ),
        CheckConstraint(
            "length(trim(key)) > 0",
            name="ck_app_metadata_key_nonempty",
        ),
    )

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    schema_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
