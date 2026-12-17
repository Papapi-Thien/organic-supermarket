"""Khuôn dữ liệu danh mục sản phẩm công khai cho khách hàng."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class CatalogItemOut(BaseModel):
    """Một sản phẩm trong danh mục: có giá và tình trạng còn hàng, không lộ số lượng tồn."""

    sku: str
    name: str
    category: str
    unit: str
    price: int
    in_stock: bool


class CatalogData(BaseModel):
    """Gói dữ liệu danh mục: danh sách nhóm hàng (để lọc) và các sản phẩm khớp bộ lọc."""

    categories: list[str]
    items: list[CatalogItemOut]


class CatalogResponse(BaseModel):
    """Phản hồi thành công cho endpoint danh mục sản phẩm."""

    success: Literal[True] = True
    data: CatalogData
