"""Lớp nền DeclarativeBase của SQLAlchemy 2.x dùng chung cho mọi bảng."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Lớp cơ sở ánh xạ bảng dữ liệu trong cơ sở dữ liệu PostgreSQL."""
