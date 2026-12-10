"""Định nghĩa bảng danh mục sản phẩm hữu cơ (products) với ràng buộc CHECK."""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Product(Base):
    """Lưu thông tin gốc của từng mặt hàng hữu cơ theo mã SKU duy nhất."""

    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint(
            "length(trim(sku)) > 0",
            name="ck_products_sku_nonempty",
        ),
        CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_products_name_nonempty",
        ),
        CheckConstraint(
            "price > 0",
            name="ck_products_price_positive",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sku: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
