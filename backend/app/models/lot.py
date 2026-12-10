"""Định nghĩa bảng lô hàng theo hạn sử dụng (lots) phục vụ quản lý tồn kho FEFO."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base

MAX_LOT_QUANTITY = 100_000


class Lot(Base):
    """Lưu thông tin từng lô hàng nhập kho, số lượng tồn và ngày hết hạn."""

    __tablename__ = "lots"
    __table_args__ = (
        CheckConstraint(
            "length(trim(lot_code)) > 0",
            name="ck_lots_lot_code_nonempty",
        ),
        CheckConstraint(
            "length(trim(sku)) > 0",
            name="ck_lots_sku_nonempty",
        ),
        CheckConstraint(
            f"quantity >= 0 AND quantity <= {MAX_LOT_QUANTITY}",
            name="ck_lots_quantity_range",
        ),
        CheckConstraint(
            "expires_at >= received_at",
            name="ck_lots_expires_on_or_after_received",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    product_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("products.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    received_at: Mapped[date] = mapped_column(Date, nullable=False)
    expires_at: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
