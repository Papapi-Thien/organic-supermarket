"""Tạo bảng products và lots kèm ràng buộc CHECK, index FEFO và bật RLS trên PostgreSQL.

Revision ID: 0002_create_products_and_lots
Revises: 0001_starter_rls_baseline
Create Date: 2026-12-05 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_create_products_and_lots"
down_revision: str | None = "0001_starter_rls_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Tạo bảng products trước, bảng lots sau và bật RLS theo chuẩn Supabase."""
    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("unit", sa.String(length=64), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "length(trim(sku)) > 0",
            name="ck_products_sku_nonempty",
        ),
        sa.CheckConstraint(
            "length(trim(name)) > 0",
            name="ck_products_name_nonempty",
        ),
        sa.CheckConstraint(
            "price > 0",
            name="ck_products_price_positive",
        ),
    )
    op.create_index("ix_products_sku", "products", ["sku"], unique=True)

    op.create_table(
        "lots",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column("lot_code", sa.String(length=64), nullable=False),
        sa.Column("sku", sa.String(length=64), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("received_at", sa.Date(), nullable=False),
        sa.Column("expires_at", sa.Date(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name="fk_lots_product_id_products",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint("lot_code", name="uq_lots_lot_code"),
        sa.CheckConstraint(
            "length(trim(lot_code)) > 0",
            name="ck_lots_lot_code_nonempty",
        ),
        sa.CheckConstraint(
            "length(trim(sku)) > 0",
            name="ck_lots_sku_nonempty",
        ),
        sa.CheckConstraint(
            "quantity >= 0 AND quantity <= 100000",
            name="ck_lots_quantity_range",
        ),
        sa.CheckConstraint(
            "expires_at >= received_at",
            name="ck_lots_expires_on_or_after_received",
        ),
    )
    op.create_index("ix_lots_sku", "lots", ["sku"], unique=False)
    op.create_index("ix_lots_product_id", "lots", ["product_id"], unique=False)
    op.create_index("ix_lots_expires_at", "lots", ["expires_at"], unique=False)

    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;")
        op.execute("ALTER TABLE public.lots ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    """Xóa bảng lots trước rồi mới xóa bảng products theo thứ tự khóa ngoại."""
    op.drop_index("ix_lots_expires_at", table_name="lots")
    op.drop_index("ix_lots_product_id", table_name="lots")
    op.drop_index("ix_lots_sku", table_name="lots")
    op.drop_table("lots")

    op.drop_index("ix_products_sku", table_name="products")
    op.drop_table("products")
