"""Các khuôn phản hồi chung và kiểm tra sức khỏe hệ thống."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthLiveData(BaseModel):
    """Dữ liệu trạng thái sống của tiến trình FastAPI."""

    status: Literal["healthy"] = "healthy"
    service: str
    environment: str


class HealthLiveResponse(BaseModel):
    """Phản hồi thành công cho endpoint kiểm tra tiến trình sống."""

    success: Literal[True] = True
    data: HealthLiveData


class HealthReadyData(BaseModel):
    """Dữ liệu trạng thái sẵn sàng kết nối cơ sở dữ liệu."""

    status: Literal["ready", "unready"]
    database: Literal["connected", "not_configured", "unavailable"]


class HealthReadyResponse(BaseModel):
    """Phản hồi thành công cho endpoint kiểm tra sẵn sàng nội bộ."""

    success: Literal[True] = True
    data: HealthReadyData


class ErrorResponse(BaseModel):
    """Phản hồi lỗi có cấu trúc an toàn không lộ chi tiết nội bộ."""

    success: Literal[False] = False
    error_code: str
    message: str
    data: HealthReadyData | None = None
