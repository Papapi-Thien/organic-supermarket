"""Router REST API đồng bộ cho phân hệ Lô hàng và gợi ý danh mục SKU."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.auth_deps import CurrentUser, require_active_role
from app.config import Settings, get_settings
from app.database import get_inventory_db
from app.schemas.inventory_import import CsvImportResponse
from app.schemas.lot import (
    LotCreate,
    LotCreateResponse,
    LotListResponse,
    LotStatusFilterLiteral,
    ProductOptionListResponse,
)
from app.services.inventory_export_service import (
    build_near_expiry_lots_csv,
    build_stock_by_sku_csv,
)
from app.services.inventory_import_service import (
    CsvImportValidationError,
    import_inventory_from_csv,
)
from app.services.lot_service import create_lot, list_lots, list_product_options
from app.services.seed_service import resolve_store_today

CSV_MEDIA_TYPE = "text/csv; charset=utf-8"


def _csv_download(content: bytes, filename: str) -> Response:
    """Đóng gói nội dung CSV thành phản hồi tải tệp về máy."""
    return Response(
        content=content,
        media_type=CSV_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

router = APIRouter(tags=["lots"])


# Phân quyền: chỉ chủ và nhân viên được xem hoặc nhập lô; danh mục sản phẩm rút gọn vẫn công khai.


@router.get("/lots", response_model=LotListResponse)
def get_lots_endpoint(
    search: str | None = Query(default=None, max_length=100),
    lot_status: LotStatusFilterLiteral = Query(default="all", alias="status"),
    _user: CurrentUser = Depends(require_active_role("owner", "staff")),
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
    _user: CurrentUser = Depends(require_active_role("owner", "staff")),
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


@router.post("/inventory/import-csv", response_model=CsvImportResponse)
def import_inventory_csv_endpoint(
    file: UploadFile = File(...),
    _user: CurrentUser = Depends(require_active_role("owner", "staff")),
    db: Session = Depends(get_inventory_db),
) -> CsvImportResponse | JSONResponse:
    """Nhập nhanh danh mục SKU (và lô hàng nếu có) từ tệp CSV theo cơ chế all-or-nothing."""
    raw_bytes = file.file.read()
    try:
        summary = import_inventory_from_csv(
            db=db,
            raw_bytes=raw_bytes,
            filename=file.filename,
        )
    except CsvImportValidationError as exc:
        return JSONResponse(
            status_code=422,
            content={
                "detail": exc.message,
                "errors": [err.model_dump() for err in exc.errors],
            },
        )
    return CsvImportResponse(data=summary)


@router.get("/inventory/export/stock")
def export_stock_csv_endpoint(
    _user: CurrentUser = Depends(require_active_role("owner", "staff")),
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Xuất tồn kho gộp theo SKU ra tệp CSV (mở bằng Excel hoặc Google Sheets)."""
    today = resolve_store_today(settings.APP_TIMEZONE)
    content = build_stock_by_sku_csv(db=db, today=today)
    return _csv_download(content, f"ton-kho-theo-sku-{today.isoformat()}.csv")


@router.get("/inventory/export/near-expiry")
def export_near_expiry_csv_endpoint(
    _user: CurrentUser = Depends(require_active_role("owner", "staff")),
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Xuất các lô còn hàng hết hạn trong 7 ngày tới (kể cả đã quá hạn) ra tệp CSV."""
    today = resolve_store_today(settings.APP_TIMEZONE)
    content = build_near_expiry_lots_csv(db=db, today=today)
    return _csv_download(content, f"lo-can-date-{today.isoformat()}.csv")
