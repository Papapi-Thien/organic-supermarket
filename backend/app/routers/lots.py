"""Router REST API đồng bộ cho phân hệ Lô hàng và gợi ý danh mục SKU."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_inventory_db
from app.schemas.lot import (
    LotCreate,
    LotCreateResponse,
    LotListResponse,
    LotStatusFilterLiteral,
    ProductOptionListResponse,
)
from app.services.lot_service import create_lot, list_lots, list_product_options

router = APIRouter(tags=["lots"])


# Lưu ý phân quyền: ở Phân hệ 1 chưa có màn hình /login và bảng users.
# Khi sang phần xác thực JWT, gắn Depends(require_role("owner", "staff")) vào các route quản trị lô.


@router.get("/lots", response_model=LotListResponse)
def get_lots_endpoint(
    search: str | None = Query(default=None, max_length=100),
    lot_status: LotStatusFilterLiteral = Query(default="all", alias="status"),
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> LotListResponse:
    """Lấy danh sách lô hàng kèm bộ đếm cảnh báo hạn dùng và ngày hiện tại."""
    data = list_lots(
        db=db,
        search=search,
        status_filter=lot_status,
        timezone_name=settings.APP_TIMEZONE,
    )
    return LotListResponse(data=data)


@router.post("/lots", response_model=LotCreateResponse, status_code=status.HTTP_201_CREATED)
def create_lot_endpoint(
    payload: LotCreate,
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> LotCreateResponse:
    """Tạo mới một lô hàng theo SKU, số lượng và ngày hết hạn."""
    created = create_lot(
        db=db,
        payload=payload,
        timezone_name=settings.APP_TIMEZONE,
    )
    return LotCreateResponse(data=created)


@router.get("/products", response_model=ProductOptionListResponse)
def get_product_options_endpoint(
    db: Session = Depends(get_inventory_db),
) -> ProductOptionListResponse:
    """Lấy danh mục SKU rút gọn để gợi ý tự hoàn thành khi nhập lô hàng."""
    items = list_product_options(db=db)
    return ProductOptionListResponse(data=items)
