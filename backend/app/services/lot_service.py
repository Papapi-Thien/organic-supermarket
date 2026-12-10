"""Nghiệp vụ quản lý lô hàng, phân loại hạn dùng và sắp xếp FEFO."""

from __future__ import annotations

from datetime import date, datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models.lot import Lot
from app.models.product import Product
from app.schemas.lot import (
    ExpiryStatusLiteral,
    LotCounts,
    LotCreate,
    LotListData,
    LotOut,
    LotStatusFilterLiteral,
    ProductOptionOut,
)
from app.services.seed_service import resolve_store_today

URGENT_MAX_DAYS = 3
WARNING_MAX_DAYS = 7


def classify_expiry(
    expires_at: date,
    today: date,
    quantity: int,
) -> tuple[int, ExpiryStatusLiteral]:
    """Tính số ngày còn lại và phân nhóm cảnh báo hạn dùng cho một lô hàng.

    Lô có số lượng bằng 0 được tách sang nhóm 'depleted' để không báo động đỏ giả.
    Với lô còn hàng (quantity > 0): <= 3 ngày là 'urgent' (đỏ), 4 đến 7 ngày là
    'warning' (vàng), trên 7 ngày là 'safe' (trắng).
    """
    days_remaining = (expires_at - today).days
    if quantity <= 0:
        return (days_remaining, "depleted")
    if days_remaining <= URGENT_MAX_DAYS:
        return (days_remaining, "urgent")
    if days_remaining <= WARNING_MAX_DAYS:
        return (days_remaining, "warning")
    return (days_remaining, "safe")


def generate_unique_lot_code(db: Session, received_at: date) -> str:
    """Sinh mã lô duy nhất theo mẫu LOT-YYYYMMDD-<6 ký tự hex>."""
    date_part = received_at.strftime("%Y%m%d")
    for _ in range(10):
        candidate = f"LOT-{date_part}-{uuid4().hex[:6].upper()}"
        exists = db.scalar(select(Lot.id).where(Lot.lot_code == candidate).limit(1))
        if exists is None:
            return candidate
    raise HTTPException(
        status_code=500,
        detail="Không thể tạo mã lô mới, vui lòng thử lại.",
    )


def _to_lot_out(lot: Lot, product: Product | None, today: date) -> LotOut:
    """Chuyển bản ghi Lot và Product sang khuôn dữ liệu trả về kèm cảnh báo hạn."""
    days_remaining, expiry_status = classify_expiry(
        expires_at=lot.expires_at,
        today=today,
        quantity=lot.quantity,
    )
    created_at = lot.created_at or datetime.now(timezone.utc)
    return LotOut(
        id=lot.id,
        lot_code=lot.lot_code,
        sku=lot.sku,
        product_name=product.name if product is not None else None,
        category=product.category if product is not None else None,
        unit=product.unit if product is not None else None,
        quantity=lot.quantity,
        received_at=lot.received_at,
        expires_at=lot.expires_at,
        days_remaining=days_remaining,
        expiry_status=expiry_status,
        created_at=created_at,
    )


def list_lots(
    db: Session,
    search: str | None = None,
    status_filter: LotStatusFilterLiteral = "all",
    today: date | None = None,
    timezone_name: str = "Asia/Ho_Chi_Minh",
) -> LotListData:
    """Liệt kê lô hàng theo thứ tự FEFO (còn hàng lên trên, hết hàng xuống cuối)."""
    ref_today = resolve_store_today(timezone_name) if today is None else today

    depleted_rank = case((Lot.quantity == 0, 1), else_=0)
    stmt = (
        select(Lot, Product)
        .outerjoin(Product, Lot.product_id == Product.id)
        .order_by(depleted_rank.asc(), Lot.expires_at.asc(), Lot.id.asc())
    )
    rows = db.execute(stmt).all()

    normalized_query = (search or "").strip().casefold()
    matched_items: list[LotOut] = []
    for lot, product in rows:
        item = _to_lot_out(lot, product, ref_today)
        if normalized_query:
            haystacks = (
                item.sku.casefold(),
                item.lot_code.casefold(),
                (item.product_name or "").casefold(),
            )
            if not any(normalized_query in text_val for text_val in haystacks):
                continue
        matched_items.append(item)

    counts = LotCounts(
        all=len(matched_items),
        urgent=sum(1 for item in matched_items if item.expiry_status == "urgent"),
        warning=sum(1 for item in matched_items if item.expiry_status == "warning"),
        safe=sum(1 for item in matched_items if item.expiry_status == "safe"),
        depleted=sum(1 for item in matched_items if item.expiry_status == "depleted"),
    )

    if status_filter == "all":
        filtered_items = matched_items
    else:
        filtered_items = [
            item for item in matched_items if item.expiry_status == status_filter
        ]

    return LotListData(
        today=ref_today,
        counts=counts,
        items=filtered_items,
    )


def create_lot(
    db: Session,
    payload: LotCreate,
    today: date | None = None,
    timezone_name: str = "Asia/Ho_Chi_Minh",
) -> LotOut:
    """Tạo lô hàng mới sau khi kiểm tra ngày hết hạn không trước hôm nay."""
    ref_today = resolve_store_today(timezone_name) if today is None else today
    if payload.expires_at < ref_today:
        raise HTTPException(
            status_code=422,
            detail="Ngày hết hạn không được trước hôm nay.",
        )

    product = db.scalar(
        select(Product).where(Product.sku == payload.sku).limit(1)
    )
    lot_code = generate_unique_lot_code(db, ref_today)

    new_lot = Lot(
        lot_code=lot_code,
        sku=payload.sku,
        product_id=product.id if product is not None else None,
        quantity=payload.quantity,
        received_at=ref_today,
        expires_at=payload.expires_at,
    )
    db.add(new_lot)
    db.commit()
    db.refresh(new_lot)
    return _to_lot_out(new_lot, product, ref_today)


def list_product_options(db: Session) -> list[ProductOptionOut]:
    """Trả danh sách sản phẩm theo thứ tự SKU tăng dần phục vụ gợi ý nhập lô."""
    products = db.scalars(select(Product).order_by(Product.sku.asc())).all()
    return [ProductOptionOut.model_validate(product) for product in products]
