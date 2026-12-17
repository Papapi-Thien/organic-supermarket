"""Khuôn kiểm tra dữ liệu đầu ra bằng Pydantic v2 cho API nhập danh mục & lô hàng từ CSV."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class CsvRowError(BaseModel):
    """Mô tả lỗi dữ liệu của một dòng cụ thể trong tệp CSV."""

    row: int
    sku: str | None = None
    message: str


class CsvImportSummary(BaseModel):
    """Thống kê kết quả sau khi nhập tệp CSV thành công."""

    total_rows: int
    products_created: int
    products_updated: int
    lots_created: int
    lots_skipped: int


class CsvImportResponse(BaseModel):
    """Phản hồi thành công cho endpoint nhập dữ liệu từ CSV."""

    success: Literal[True] = True
    data: CsvImportSummary
