"""Nghiệp vụ nhập nhanh danh mục sản phẩm (SKU) và lô hàng từ tệp CSV theo cơ chế all-or-nothing."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.lot import MAX_LOT_QUANTITY, Lot
from app.models.product import Product
from app.schemas.inventory_import import CsvImportSummary, CsvRowError

MAX_CSV_FILE_BYTES = 2 * 1024 * 1024  # 2 MB
MAX_REPORTED_ERRORS = 50

REQUIRED_PRODUCT_COLUMNS: tuple[str, ...] = ("sku", "name", "category", "unit", "price")
OPTIONAL_LOT_COLUMNS: tuple[str, ...] = ("lot_code", "quantity", "received_at", "expires_at")

_ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_INT_PATTERN = re.compile(r"^[+-]?\d+$")


class CsvImportValidationError(Exception):
    """Ngoại lệ khi tệp CSV có ít nhất một dòng lỗi (hủy toàn bộ giao dịch)."""

    def __init__(self, message: str, errors: list[CsvRowError]) -> None:
        super().__init__(message)
        self.message = message
        self.errors = errors


@dataclass(frozen=True)
class _ParsedProductRow:
    sku: str
    name: str
    category: str
    unit: str
    price: int


@dataclass(frozen=True)
class _ParsedLotRow:
    lot_code: str
    sku: str
    quantity: int
    received_at: date
    expires_at: date


def _parse_iso_date(raw_value: str) -> date | None:
    trimmed = raw_value.strip()
    if not _ISO_DATE_PATTERN.match(trimmed):
        return None
    try:
        return date.fromisoformat(trimmed)
    except ValueError:
        return None


def _parse_int(raw_value: str) -> int | None:
    trimmed = raw_value.strip()
    if not _INT_PATTERN.match(trimmed):
        return None
    return int(trimmed)


def import_inventory_from_csv(
    db: Session,
    raw_bytes: bytes,
    filename: str | None = None,
) -> CsvImportSummary:
    """Đọc, kiểm tra toàn bộ dòng CSV và lưu vào CSDL trong 1 giao dịch all-or-nothing.

    Nếu có bất kỳ dòng nào sai định dạng hoặc vi phạm ràng buộc, không có bản ghi nào
    được lưu vào cơ sở dữ liệu và hệ thống trả về danh sách lỗi chi tiết theo từng dòng.
    """
    if filename and not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Chỉ hỗ trợ tệp định dạng .csv (xuất từ Google Sheets hoặc Excel).",
        )

    if not raw_bytes:
        raise HTTPException(
            status_code=400,
            detail="Tệp CSV đang trống. Vui lòng chọn tệp có dữ liệu.",
        )

    if len(raw_bytes) > MAX_CSV_FILE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Tệp CSV vượt quá dung lượng tối đa 2 MB.",
        )

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail="Tệp CSV phải dùng bảng mã UTF-8. Vui lòng lưu lại dạng CSV UTF-8 rồi thử lại.",
        ) from exc

    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames:
        raise HTTPException(
            status_code=422,
            detail="Không tìm thấy dòng tiêu đề cột trong tệp CSV.",
        )

    normalized_headers = [
        (col or "").strip().lower() for col in reader.fieldnames if col is not None
    ]
    reader.fieldnames = normalized_headers
    header_set = set(normalized_headers)

    missing_required = [col for col in REQUIRED_PRODUCT_COLUMNS if col not in header_set]
    if missing_required:
        raise HTTPException(
            status_code=422,
            detail=f"Thiếu cột bắt buộc trong tệp CSV: {', '.join(missing_required)}.",
        )

    present_lot_cols = [col for col in OPTIONAL_LOT_COLUMNS if col in header_set]
    has_lot_columns = len(present_lot_cols) == len(OPTIONAL_LOT_COLUMNS)
    if present_lot_cols and not has_lot_columns:
        missing_lot = [col for col in OPTIONAL_LOT_COLUMNS if col not in header_set]
        raise HTTPException(
            status_code=422,
            detail=(
                "Tệp CSV có một phần cột lô hàng nhưng bị thiếu: "
                f"{', '.join(missing_lot)}. Cần đủ 4 cột: {', '.join(OPTIONAL_LOT_COLUMNS)}."
            ),
        )

    parsed_products: dict[str, _ParsedProductRow] = {}
    parsed_lots: list[_ParsedLotRow] = []
    seen_lot_codes: set[str] = set()
    errors: list[CsvRowError] = []
    total_rows = 0

    for row_number, raw_row in enumerate(reader, start=2):
        # Bỏ qua dòng hoàn toàn trống ở cuối tệp
        values = [(v or "").strip() for k, v in raw_row.items() if k is not None]
        if not any(values):
            continue

        total_rows += 1
        row_errors: list[str] = []

        sku = (raw_row.get("sku") or "").strip().upper()
        name = (raw_row.get("name") or "").strip()
        category = (raw_row.get("category") or "").strip()
        unit = (raw_row.get("unit") or "").strip()
        raw_price = (raw_row.get("price") or "").strip()

        if not sku:
            row_errors.append("Thiếu mã SKU.")
        elif len(sku) > 64:
            row_errors.append("Mã SKU không được vượt quá 64 ký tự.")

        if not name:
            row_errors.append("Thiếu tên sản phẩm.")
        elif len(name) > 255:
            row_errors.append("Tên sản phẩm không được vượt quá 255 ký tự.")

        if not category:
            row_errors.append("Thiếu nhóm hàng.")
        elif len(category) > 100:
            row_errors.append("Nhóm hàng không được vượt quá 100 ký tự.")

        if not unit:
            row_errors.append("Thiếu đơn vị tính.")
        elif len(unit) > 64:
            row_errors.append("Đơn vị tính không được vượt quá 64 ký tự.")

        price = _parse_int(raw_price)
        if price is None or price <= 0:
            row_errors.append("Giá bán phải là số nguyên lớn hơn 0.")

        lot_row: _ParsedLotRow | None = None
        if has_lot_columns:
            raw_lot_code = (raw_row.get("lot_code") or "").strip().upper()
            raw_qty = (raw_row.get("quantity") or "").strip()
            raw_received = (raw_row.get("received_at") or "").strip()
            raw_expires = (raw_row.get("expires_at") or "").strip()

            any_lot_value = any((raw_lot_code, raw_qty, raw_received, raw_expires))
            if any_lot_value:
                if not raw_lot_code:
                    row_errors.append("Thiếu mã lô (lot_code).")
                elif len(raw_lot_code) > 64:
                    row_errors.append("Mã lô không được vượt quá 64 ký tự.")
                elif raw_lot_code in seen_lot_codes:
                    row_errors.append(f"Mã lô '{raw_lot_code}' bị trùng ngay trong tệp CSV.")

                qty = _parse_int(raw_qty)
                if qty is None or qty < 0 or qty > MAX_LOT_QUANTITY:
                    row_errors.append(f"Số lượng lô phải là số nguyên từ 0 đến {MAX_LOT_QUANTITY}.")

                received_at = _parse_iso_date(raw_received)
                if received_at is None:
                    row_errors.append("Ngày nhập (received_at) phải đúng định dạng YYYY-MM-DD.")

                expires_at = _parse_iso_date(raw_expires)
                if expires_at is None:
                    row_errors.append("Ngày hết hạn (expires_at) phải đúng định dạng YYYY-MM-DD.")

                if received_at is not None and expires_at is not None and expires_at < received_at:
                    row_errors.append("Ngày hết hạn không được nhỏ hơn ngày nhập.")

                if (
                    not row_errors
                    and raw_lot_code
                    and qty is not None
                    and received_at is not None
                    and expires_at is not None
                ):
                    seen_lot_codes.add(raw_lot_code)
                    lot_row = _ParsedLotRow(
                        lot_code=raw_lot_code,
                        sku=sku,
                        quantity=qty,
                        received_at=received_at,
                        expires_at=expires_at,
                    )

        if row_errors:
            errors.append(
                CsvRowError(
                    row=row_number,
                    sku=sku or None,
                    message=" ".join(row_errors),
                )
            )
            continue

        assert price is not None
        parsed_products[sku] = _ParsedProductRow(
            sku=sku,
            name=name,
            category=category,
            unit=unit,
            price=price,
        )
        if lot_row is not None:
            parsed_lots.append(lot_row)

    if total_rows == 0:
        raise HTTPException(
            status_code=422,
            detail="Tệp CSV không có dòng dữ liệu nào.",
        )

    if errors:
        total_err_count = len(errors)
        raise CsvImportValidationError(
            message=(
                f"Phát hiện {total_err_count} dòng dữ liệu chưa hợp lệ trong tệp CSV. "
                "Toàn bộ thao tác đã được hủy để đảm bảo dữ liệu sạch 100%."
            ),
            errors=errors[:MAX_REPORTED_ERRORS],
        )

    # Giao dịch all-or-nothing: chỉ commit khi toàn bộ sản phẩm và lô hàng hợp lệ
    products_created = 0
    products_updated = 0
    lots_created = 0
    lots_skipped = 0

    try:
        all_skus = list(parsed_products.keys())
        existing_products = {
            prod.sku: prod
            for prod in db.scalars(select(Product).where(Product.sku.in_(all_skus))).all()
        }

        products_by_sku: dict[str, Product] = {}
        for sku, p_row in parsed_products.items():
            existing = existing_products.get(sku)
            if existing is not None:
                existing.name = p_row.name
                existing.category = p_row.category
                existing.unit = p_row.unit
                existing.price = p_row.price
                products_by_sku[sku] = existing
                products_updated += 1
            else:
                new_product = Product(
                    sku=p_row.sku,
                    name=p_row.name,
                    category=p_row.category,
                    unit=p_row.unit,
                    price=p_row.price,
                )
                db.add(new_product)
                products_by_sku[sku] = new_product
                products_created += 1

        db.flush()

        if parsed_lots:
            all_lot_codes = [item.lot_code for item in parsed_lots]
            existing_lot_codes = set(
                db.scalars(select(Lot.lot_code).where(Lot.lot_code.in_(all_lot_codes))).all()
            )
            new_lots: list[Lot] = []
            for l_row in parsed_lots:
                if l_row.lot_code in existing_lot_codes:
                    lots_skipped += 1
                    continue
                new_lots.append(
                    Lot(
                        lot_code=l_row.lot_code,
                        sku=l_row.sku,
                        product_id=products_by_sku[l_row.sku].id,
                        quantity=l_row.quantity,
                        received_at=l_row.received_at,
                        expires_at=l_row.expires_at,
                    )
                )
                lots_created += 1
            if new_lots:
                db.add_all(new_lots)

        db.commit()
    except Exception:
        db.rollback()
        raise

    return CsvImportSummary(
        total_rows=total_rows,
        products_created=products_created,
        products_updated=products_updated,
        lots_created=lots_created,
        lots_skipped=lots_skipped,
    )
