"""Dịch vụ nạp dữ liệu mẫu CSV vào cơ sở dữ liệu theo cơ chế lũy đẳng và dịch ngày trong RAM."""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lot import Lot
from app.models.product import Product

DEFAULT_SAMPLE_CSV_PATH = (
    Path(__file__).resolve().parents[3] / "sample-data" / "organic_inventory_sample.csv"
)


def resolve_store_today(timezone_name: str = "Asia/Ho_Chi_Minh") -> date:
    """Lấy ngày hiện tại theo múi giờ vận hành của cửa hàng."""
    return datetime.now(ZoneInfo(timezone_name)).date()


def seed_sample_inventory_if_empty(
    db: Session,
    csv_path: Path | None = None,
    today: date | None = None,
    timezone_name: str = "Asia/Ho_Chi_Minh",
) -> tuple[int, int]:
    """Nạp 68 mặt hàng và 88 lô mẫu từ CSV khi cả hai bảng còn trống.

    Toàn bộ ngày nhập và ngày hết hạn được dịch trong bộ nhớ khớp với ngày hiện tại
    (anchor_date = min(expires_at) - 1 ngày), giữ nguyên tệp CSV gốc trên đĩa.
    """
    has_product = db.scalar(select(Product.id).limit(1)) is not None
    has_lot = db.scalar(select(Lot.id).limit(1)) is not None
    if has_product or has_lot:
        return (0, 0)

    source_path = DEFAULT_SAMPLE_CSV_PATH if csv_path is None else csv_path
    if not source_path.is_file():
        return (0, 0)

    with source_path.open("r", encoding="utf-8", newline="") as handle:
        raw_rows = list(csv.DictReader(handle))

    if not raw_rows:
        return (0, 0)

    parsed_rows: list[dict[str, object]] = []
    min_expires: date | None = None

    for row in raw_rows:
        sku = (row["sku"] or "").strip().upper()
        name = (row["name"] or "").strip()
        category = (row["category"] or "").strip()
        unit = (row["unit"] or "").strip()
        price = int((row["price"] or "").strip())
        lot_code = (row["lot_code"] or "").strip().upper()
        quantity = int((row["quantity"] or "").strip())
        received_at = date.fromisoformat((row["received_at"] or "").strip())
        expires_at = date.fromisoformat((row["expires_at"] or "").strip())

        if min_expires is None or expires_at < min_expires:
            min_expires = expires_at

        parsed_rows.append(
            {
                "sku": sku,
                "name": name,
                "category": category,
                "unit": unit,
                "price": price,
                "lot_code": lot_code,
                "quantity": quantity,
                "received_at": received_at,
                "expires_at": expires_at,
            }
        )

    assert min_expires is not None
    target_today = resolve_store_today(timezone_name) if today is None else today
    anchor_date = min_expires - timedelta(days=1)
    shift_delta = timedelta(days=(target_today - anchor_date).days)

    products_by_sku: dict[str, Product] = {}
    for item in parsed_rows:
        sku = str(item["sku"])
        if sku not in products_by_sku:
            product = Product(
                sku=sku,
                name=str(item["name"]),
                category=str(item["category"]),
                unit=str(item["unit"]),
                price=int(item["price"]),
            )
            db.add(product)
            products_by_sku[sku] = product

    db.flush()

    lots_to_insert: list[Lot] = []
    for item in parsed_rows:
        sku = str(item["sku"])
        received_date = item["received_at"]
        expires_date = item["expires_at"]
        assert isinstance(received_date, date) and isinstance(expires_date, date)
        lots_to_insert.append(
            Lot(
                lot_code=str(item["lot_code"]),
                sku=sku,
                product_id=products_by_sku[sku].id,
                quantity=int(item["quantity"]),
                received_at=received_date + shift_delta,
                expires_at=expires_date + shift_delta,
            )
        )

    db.add_all(lots_to_insert)
    db.commit()
    return (len(products_by_sku), len(lots_to_insert))
