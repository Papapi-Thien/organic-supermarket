"""Nghiệp vụ xuất tồn kho theo SKU và danh sách lô cận date ra tệp CSV cho Excel/Google Sheets."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lot import Lot
from app.models.product import Product
from app.services.lot_service import URGENT_MAX_DAYS, WARNING_MAX_DAYS, list_lots

STOCK_CSV_HEADERS: tuple[str, ...] = (
    "Mã SKU",
    "Tên sản phẩm",
    "Nhóm hàng",
    "Đơn vị",
    "Giá bán",
    "Tổng tồn",
    "Tồn đã quá hạn",
    "Số lô còn hàng",
    "Số lô đã quá hạn",
    "Số lô khẩn cấp (0–3 ngày)",
    "Số lô sắp hết hạn (4–7 ngày)",
    "Số lô an toàn (trên 7 ngày)",
    "Hạn gần nhất",
    "Số ngày còn lại",
)

NEAR_EXPIRY_CSV_HEADERS: tuple[str, ...] = (
    "Mã lô",
    "Mã SKU",
    "Tên sản phẩm",
    "Nhóm hàng",
    "Đơn vị",
    "Số lượng tồn",
    "Ngày nhập",
    "Ngày hết hạn",
    "Số ngày còn lại",
    "Trạng thái",
)

# Ký tự đầu ô khiến Excel/Google Sheets hiểu nhầm thành công thức (lỗ hổng CSV injection)
_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: object) -> object:
    """Thêm dấu nháy đơn trước chuỗi bắt đầu bằng ký tự công thức; giữ nguyên số và ngày."""
    if isinstance(value, str) and value.lstrip(" ").startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def _to_csv_bytes(headers: tuple[str, ...], rows: list[list[object]]) -> bytes:
    """Ghi CSV ngăn cách dấu phẩy, mã hóa UTF-8 kèm BOM để Excel hiển thị đúng tiếng Việt."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    for row in rows:
        writer.writerow([sanitize_csv_cell(cell) for cell in row])
    return buffer.getvalue().encode("utf-8-sig")


def describe_lot_expiry(days_remaining: int) -> str:
    """Nhãn trạng thái dễ đọc cho người đi kiểm kho, tách riêng lô đã quá hạn."""
    if days_remaining < 0:
        return "Đã quá hạn"
    if days_remaining <= URGENT_MAX_DAYS:
        return f"Khẩn cấp (còn {days_remaining} ngày)"
    return f"Sắp hết hạn (còn {days_remaining} ngày)"


@dataclass
class _SkuStock:
    sku: str
    name: str = ""
    category: str = ""
    unit: str = ""
    price: int | None = None
    total_quantity: int = 0
    expired_quantity: int = 0
    active_lot_count: int = 0
    overdue_lots: int = 0
    urgent_lots: int = 0
    warning_lots: int = 0
    safe_lots: int = 0
    nearest_expiry: date | None = None


def build_stock_by_sku_csv(db: Session, today: date) -> bytes:
    """Tồn kho gộp theo SKU, gồm cả SKU đã hết hàng để biết món nào cần nhập thêm."""
    stocks: dict[str, _SkuStock] = {}

    for product in db.scalars(select(Product)).all():
        stocks[product.sku] = _SkuStock(
            sku=product.sku,
            name=product.name,
            category=product.category,
            unit=product.unit,
            price=product.price,
        )

    for lot in db.scalars(select(Lot)).all():
        # Lô nhập theo SKU chưa có trong danh mục vẫn được liệt kê để không bỏ sót tồn
        stock = stocks.setdefault(lot.sku, _SkuStock(sku=lot.sku))
        if lot.quantity <= 0:
            continue
        stock.total_quantity += lot.quantity
        stock.active_lot_count += 1
        if lot.expires_at < today:
            stock.expired_quantity += lot.quantity

        # Đếm số lô còn hàng theo 4 nhóm hạn dùng, cùng ngưỡng với bảng Lô hàng trên web
        days_left = (lot.expires_at - today).days
        if days_left < 0:
            stock.overdue_lots += 1
        elif days_left <= URGENT_MAX_DAYS:
            stock.urgent_lots += 1
        elif days_left <= WARNING_MAX_DAYS:
            stock.warning_lots += 1
        else:
            stock.safe_lots += 1

        if stock.nearest_expiry is None or lot.expires_at < stock.nearest_expiry:
            stock.nearest_expiry = lot.expires_at

    rows: list[list[object]] = []
    for stock in sorted(stocks.values(), key=lambda item: item.sku):
        days_remaining: int | str = (
            (stock.nearest_expiry - today).days if stock.nearest_expiry is not None else ""
        )

        rows.append(
            [
                stock.sku,
                stock.name,
                stock.category,
                stock.unit,
                stock.price if stock.price is not None else "",
                stock.total_quantity,
                stock.expired_quantity,
                stock.active_lot_count,
                stock.overdue_lots,
                stock.urgent_lots,
                stock.warning_lots,
                stock.safe_lots,
                stock.nearest_expiry.isoformat() if stock.nearest_expiry else "",
                days_remaining,
            ]
        )

    return _to_csv_bytes(STOCK_CSV_HEADERS, rows)


def build_near_expiry_lots_csv(db: Session, today: date) -> bytes:
    """Các lô còn hàng hết hạn trong 7 ngày tới (kể cả đã quá hạn), xếp FEFO."""
    lot_data = list_lots(db=db, status_filter="all", today=today)

    rows: list[list[object]] = []
    for item in lot_data.items:
        if item.quantity <= 0 or item.days_remaining > WARNING_MAX_DAYS:
            continue
        rows.append(
            [
                item.lot_code,
                item.sku,
                item.product_name or "",
                item.category or "",
                item.unit or "",
                item.quantity,
                item.received_at.isoformat(),
                item.expires_at.isoformat(),
                item.days_remaining,
                describe_lot_expiry(item.days_remaining),
            ]
        )

    return _to_csv_bytes(NEAR_EXPIRY_CSV_HEADERS, rows)
