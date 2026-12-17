"""Router REST API danh mục sản phẩm công khai (chỉ đọc) cho khách hàng."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_inventory_db
from app.schemas.catalog import CatalogResponse
from app.services.catalog_service import list_catalog

router = APIRouter(tags=["catalog"])


@router.get("/catalog", response_model=CatalogResponse)
def get_catalog_endpoint(
    search: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> CatalogResponse:
    """Danh mục sản phẩm kèm giá và tình trạng còn hàng, không cần đăng nhập."""
    data = list_catalog(
        db=db,
        search=search,
        category=category,
        timezone_name=settings.APP_TIMEZONE,
    )
    return CatalogResponse(data=data)
