"""Khởi tạo bảng nền app_metadata kèm CHECK và bật Row Level Security.

Revision ID: 0001_starter_rls_baseline
Revises:
Create Date: 2026-01-01 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_starter_rls_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Tạo bảng nền app_metadata có CHECK và bật RLS theo chuẩn Supabase."""
    op.create_table(
        "app_metadata",
        sa.Column("key", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.Column(
            "schema_version",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "schema_version >= 1",
            name="ck_app_metadata_schema_version_positive",
        ),
        sa.CheckConstraint(
            "length(trim(key)) > 0",
            name="ck_app_metadata_key_nonempty",
        ),
    )
    op.execute("ALTER TABLE public.app_metadata ENABLE ROW LEVEL SECURITY;")


def downgrade() -> None:
    """Xóa bảng nền app_metadata khi hạ phiên bản lược đồ."""
    op.drop_table("app_metadata")
