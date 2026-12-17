"""Nghiệp vụ danh mục sản phẩm cho khách: giá bán và tình trạng còn hàng theo lô còn hạn."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lot import Lot
from app.models.product import Product
from app.schemas.catalog import CatalogData, CatalogItemOut
from app.services.seed_service import resolve_store_today


def list_catalog(
    db: Session,
    search: str | None = None,
    category: str | None = None,
    today: date | None = None,
    timezone_name: str = "Asia/Ho_Chi_Minh",
) -> CatalogData:
    """Liệt kê sản phẩm theo nhóm hàng rồi tên. Còn hàng = có lô `quantity > 0` chưa hết hạn."""
    ref_today = resolve_store_today(timezone_name) if today is None else today

    in_stock_skus = set(
        db.scalars(
            select(Lot.sku).where(Lot.quantity > 0, Lot.expires_at >= ref_today).distinct()
        )
    )
    products = db.scalars(
        select(Product).order_by(Product.category.asc(), Product.name.asc())
    ).all()

    categories = sorted({product.category for product in products})
    normalized_query = (search or "").strip().casefold()
    normalized_category = (category or "").strip().casefold()

    items: list[CatalogItemOut] = []
    for product in products:
        if normalized_category and product.category.casefold() != normalized_category:
            continue
        if normalized_query and normalized_query not in product.name.casefold() and (
            normalized_query not in product.sku.casefold()
        ):
            continue
        items.append(
            CatalogItemOut(
                sku=product.sku,
                name=product.name,
                category=product.category,
                unit=product.unit,
                price=product.price,
                in_stock=product.sku in in_stock_skus,
            )
        )
    return CatalogData(categories=categories, items=items)
