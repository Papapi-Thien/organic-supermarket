"""Khuôn dữ liệu xác thực JWT và vai trò người dùng."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RoleLiteral = Literal["owner", "staff", "customer"]


class TokenPrincipal(BaseModel):
    """Thông tin định danh trích xuất từ JWT đã xác thực hợp lệ."""

    sub: str = Field(min_length=1)
    role: RoleLiteral
    exp: int
