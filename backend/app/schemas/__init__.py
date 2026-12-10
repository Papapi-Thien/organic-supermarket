"""Gói khuôn kiểm tra dữ liệu vào và ra bằng Pydantic v2."""

from app.schemas.auth import RoleLiteral, TokenPrincipal
from app.schemas.common import (
    ErrorResponse,
    HealthLiveData,
    HealthLiveResponse,
    HealthReadyData,
    HealthReadyResponse,
)
from app.schemas.lot import (
    ExpiryStatusLiteral,
    LotCounts,
    LotCreate,
    LotCreateResponse,
    LotListData,
    LotListResponse,
    LotOut,
    LotStatusFilterLiteral,
    ProductOptionListResponse,
    ProductOptionOut,
)

__all__ = [
    "ErrorResponse",
    "ExpiryStatusLiteral",
    "HealthLiveData",
    "HealthLiveResponse",
    "HealthReadyData",
    "HealthReadyResponse",
    "LotCounts",
    "LotCreate",
    "LotCreateResponse",
    "LotListData",
    "LotListResponse",
    "LotOut",
    "LotStatusFilterLiteral",
    "ProductOptionListResponse",
    "ProductOptionOut",
    "RoleLiteral",
    "TokenPrincipal",
]
