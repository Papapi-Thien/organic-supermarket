"""Khuôn kiểm tra dữ liệu vào và ra bằng Pydantic v2 cho phân hệ Lô hàng."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator
from pydantic_core import PydanticCustomError

from app.models.lot import MAX_LOT_QUANTITY

ExpiryStatusLiteral = Literal["urgent", "warning", "safe", "depleted"]
LotStatusFilterLiteral = Literal["all", "urgent", "warning", "safe", "depleted"]

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_STRING_PATTERN = re.compile(r"^[+-]?\d+$")


class LotCreate(BaseModel):
    """Dữ liệu đầu vào khi tạo mới một lô hàng."""

    sku: str
    quantity: int
    expires_at: date

    @field_validator("sku", mode="before")
    @classmethod
    def validate_sku(cls, value: Any) -> str:
        """Chuẩn hóa mã SKU in hoa và chặn SKU trống hoặc quá dài."""
        if value is None:
            raise PydanticCustomError("sku_required", "Vui lòng nhập mã SKU.")
        if not isinstance(value, str):
            raise PydanticCustomError("sku_type", "Mã SKU phải là chuỗi ký tự hợp lệ.")
        cleaned = value.strip().upper()
        if not cleaned:
            raise PydanticCustomError("sku_empty", "Mã SKU không được để trống.")
        if len(cleaned) > 64:
            raise PydanticCustomError("sku_too_long", "Mã SKU không được vượt quá 64 ký tự.")
        return cleaned

    @field_validator("quantity", mode="before")
    @classmethod
    def parse_quantity(cls, value: Any) -> int:
        """Kiểm tra kiểu số nguyên trước khi kiểm tra khoảng giá trị."""
        if value is None or value == "":
            raise PydanticCustomError("quantity_required", "Vui lòng nhập số lượng.")
        if isinstance(value, bool):
            raise PydanticCustomError("quantity_invalid", "Số lượng phải là số nguyên hợp lệ.")
        if isinstance(value, int):
            return value
        if isinstance(value, str):
            trimmed = value.strip()
            if _INT_STRING_PATTERN.match(trimmed):
                return int(trimmed)
        raise PydanticCustomError("quantity_invalid", "Số lượng phải là số nguyên hợp lệ.")

    @field_validator("quantity", mode="after")
    @classmethod
    def validate_quantity_range(cls, value: int) -> int:
        """Chặn số lượng nhỏ hơn hoặc bằng 0 và vượt ngưỡng trần 100.000."""
        if value <= 0:
            raise PydanticCustomError("quantity_positive", "Số lượng phải lớn hơn 0.")
        if value > MAX_LOT_QUANTITY:
            raise PydanticCustomError(
                "quantity_max",
                "Số lượng không được vượt quá 100.000.",
            )
        return value

    @field_validator("expires_at", mode="before")
    @classmethod
    def parse_expires_at(cls, value: Any) -> date:
        """Kiểm tra định dạng ngày hết hạn chuẩn YYYY-MM-DD."""
        if value is None or value == "":
            raise PydanticCustomError("expires_at_required", "Vui lòng chọn ngày hết hạn.")
        if isinstance(value, date) and not isinstance(value, datetime):
            return value
        if isinstance(value, str):
            trimmed = value.strip()
            if _ISO_DATE_PATTERN.match(trimmed):
                try:
                    return date.fromisoformat(trimmed)
                except ValueError as exc:
                    raise PydanticCustomError(
                        "expires_at_invalid",
                        "Ngày hết hạn không tồn tại, vui lòng kiểm tra lại.",
                    ) from exc
        raise PydanticCustomError(
            "expires_at_invalid",
            "Ngày hết hạn không hợp lệ, vui lòng dùng định dạng YYYY-MM-DD.",
        )


class LotOut(BaseModel):
    """Thông tin chi tiết một lô hàng kèm trạng thái cảnh báo hạn dùng."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    lot_code: str
    sku: str
    product_name: str | None = None
    category: str | None = None
    unit: str | None = None
    quantity: int
    received_at: date
    expires_at: date
    days_remaining: int
    expiry_status: ExpiryStatusLiteral
    created_at: datetime


class LotCounts(BaseModel):
    """Thống kê số lượng lô theo từng nhóm hạn dùng."""

    all: int
    urgent: int
    warning: int
    safe: int
    depleted: int


class LotListData(BaseModel):
    """Gói dữ liệu danh sách lô hàng kèm ngày hiện tại của cửa hàng."""

    today: date
    counts: LotCounts
    items: list[LotOut]


class LotListResponse(BaseModel):
    """Phản hồi thành công cho endpoint liệt kê lô hàng."""

    success: Literal[True] = True
    data: LotListData


class LotCreateResponse(BaseModel):
    """Phản hồi thành công cho endpoint tạo lô hàng mới."""

    success: Literal[True] = True
    data: LotOut


class ProductOptionOut(BaseModel):
    """Thông tin rút gọn của sản phẩm dùng cho gợi ý SKU trên biểu mẫu nhập lô."""

    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    category: str
    unit: str


class ProductOptionListResponse(BaseModel):
    """Phản hồi thành công cho danh sách gợi ý SKU sản phẩm."""

    success: Literal[True] = True
    data: list[ProductOptionOut]
