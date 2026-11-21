#!/usr/bin/env python3
"""Công cụ làm mới và kiểm tra ngày hạn sử dụng cho bộ dữ liệu mẫu CSV."""

from __future__ import annotations

import argparse
import csv
import io
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import TextIO

UTC_PLUS_7 = timezone(timedelta(hours=7))

EXPECTED_HEADERS = [
    "sku",
    "name",
    "category",
    "unit",
    "price",
    "lot_code",
    "quantity",
    "received_at",
    "expires_at",
]

MIN_UNIQUE_SKUS = 60
MAX_UNIQUE_SKUS = 80
MIN_TOTAL_ROWS = 84
MAX_TOTAL_ROWS = 92
MIN_MULTI_LOT_SKUS = 12
MIN_RED_LOTS = 10
MIN_YELLOW_LOTS = 12
MIN_GREEN_LOTS = 40
MIN_DEPLETED_NEAR_EXPIRY_LOTS = 2


@dataclass(frozen=True)
class InventoryRow:
    sku: str
    name: str
    category: str
    unit: str
    price: int
    lot_code: str
    quantity: int
    received_at: date
    expires_at: date


def configure_console_streams() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def safe_print(message: str, *, file: TextIO | None = None) -> None:
    target = sys.stdout if file is None else file
    try:
        print(message, file=target)
    except UnicodeEncodeError:
        encoding = getattr(target, "encoding", None) or "ascii"
        sanitized = message.encode(encoding, errors="replace").decode(
            encoding, errors="replace"
        )
        print(sanitized, file=target)


def default_csv_path() -> Path:
    return Path(__file__).resolve().parents[1] / "sample-data" / "organic_inventory_sample.csv"


def parse_iso_date(raw_value: str, field_name: str, row_number: int | None = None) -> date:
    prefix = f"Dòng {row_number}: " if row_number is not None else ""
    if len(raw_value) != 10 or raw_value[4] != "-" or raw_value[7] != "-":
        raise ValueError(
            f"{prefix}Trường {field_name} phải có định dạng YYYY-MM-DD, nhận được '{raw_value}'."
        )
    try:
        return date.fromisoformat(raw_value)
    except ValueError as exc:
        raise ValueError(
            f"{prefix}Ngày không hợp lệ ở trường {field_name}: '{raw_value}'."
        ) from exc


def parse_non_negative_int(
    raw_value: str, field_name: str, row_number: int, strictly_positive: bool
) -> int:
    stripped = raw_value.strip()
    if stripped != raw_value or not stripped or stripped.startswith("+"):
        raise ValueError(
            f"Dòng {row_number}: Trường {field_name} phải là số nguyên sạch, "
            f"nhận được '{raw_value}'."
        )
    try:
        number = int(stripped)
    except ValueError as exc:
        raise ValueError(
            f"Dòng {row_number}: Trường {field_name} không phải số nguyên: '{raw_value}'."
        ) from exc
    if strictly_positive and number <= 0:
        raise ValueError(
            f"Dòng {row_number}: Trường {field_name} phải lớn hơn 0, nhận được {number}."
        )
    if not strictly_positive and number < 0:
        raise ValueError(
            f"Dòng {row_number}: Trường {field_name} phải lớn hơn hoặc bằng 0, "
            f"nhận được {number}."
        )
    return number


def load_inventory_rows(csv_path: Path, strict_encoding_check: bool) -> list[InventoryRow]:
    if not csv_path.is_file():
        raise ValueError(f"Không tìm thấy tệp dữ liệu mẫu tại: {csv_path}")

    raw_bytes = csv_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Tệp CSV không được chứa UTF-8 BOM.")
    if strict_encoding_check and b"\r" in raw_bytes:
        raise ValueError("Tệp CSV bắt buộc dùng ký tự xuống dòng LF (không chứa CR).")

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("Tệp CSV không đúng bảng mã UTF-8.") from exc

    if not text.strip():
        raise ValueError("Tệp CSV đang rỗng.")

    reader = csv.reader(io.StringIO(text))
    try:
        headers = next(reader)
    except StopIteration as exc:
        raise ValueError("Tệp CSV thiếu dòng tiêu đề cột.") from exc

    if headers != EXPECTED_HEADERS:
        raise ValueError(
            f"Tiêu đề cột CSV không khớp hợp đồng. Kỳ vọng {EXPECTED_HEADERS}, "
            f"nhận được {headers}."
        )

    rows: list[InventoryRow] = []
    for line_idx, raw_cols in enumerate(reader, start=2):
        if len(raw_cols) != len(EXPECTED_HEADERS):
            raise ValueError(
                f"Dòng {line_idx}: Số cột phải đúng {len(EXPECTED_HEADERS)}, "
                f"nhận được {len(raw_cols)}."
            )
        (
            sku,
            name,
            category,
            unit,
            price_raw,
            lot_code,
            qty_raw,
            received_raw,
            expires_raw,
        ) = raw_cols
        for col_name, col_val in (
            ("sku", sku),
            ("name", name),
            ("category", category),
            ("unit", unit),
            ("lot_code", lot_code),
        ):
            if not col_val or col_val != col_val.strip():
                raise ValueError(
                    f"Dòng {line_idx}: Trường {col_name} rỗng hoặc thừa khoảng trắng đầu/cuối."
                )

        price = parse_non_negative_int(price_raw, "price", line_idx, strictly_positive=True)
        quantity = parse_non_negative_int(qty_raw, "quantity", line_idx, strictly_positive=False)
        received_at = parse_iso_date(received_raw, "received_at", line_idx)
        expires_at = parse_iso_date(expires_raw, "expires_at", line_idx)

        if received_at > expires_at:
            raise ValueError(
                f"Dòng {line_idx}: Ngày nhập ({received_at}) không được lớn hơn "
                f"hạn dùng ({expires_at})."
            )

        rows.append(
            InventoryRow(
                sku=sku,
                name=name,
                category=category,
                unit=unit,
                price=price,
                lot_code=lot_code,
                quantity=quantity,
                received_at=received_at,
                expires_at=expires_at,
            )
        )

    return rows


def validate_dataset(rows: list[InventoryRow], as_of_date: date) -> None:
    total_rows = len(rows)
    if not (MIN_TOTAL_ROWS <= total_rows <= MAX_TOTAL_ROWS):
        raise ValueError(
            f"Tổng số dòng dữ liệu phải trong đoạn [{MIN_TOTAL_ROWS}, {MAX_TOTAL_ROWS}], "
            f"hiện có {total_rows}."
        )

    sku_meta: dict[str, tuple[str, str, str, int]] = {}
    sku_active_expiries: dict[str, set[date]] = {}
    seen_lots: set[str] = set()

    for idx, row in enumerate(rows, start=2):
        if row.lot_code in seen_lots:
            raise ValueError(f"Dòng {idx}: Mã lô '{row.lot_code}' bị trùng lặp.")
        seen_lots.add(row.lot_code)

        meta = (row.name, row.category, row.unit, row.price)
        if row.sku in sku_meta and sku_meta[row.sku] != meta:
            raise ValueError(
                f"Dòng {idx}: Mã SKU '{row.sku}' không đồng nhất thông tin sản phẩm giữa các lô."
            )
        sku_meta[row.sku] = meta

        if row.quantity > 0:
            sku_active_expiries.setdefault(row.sku, set()).add(row.expires_at)

    unique_skus = len(sku_meta)
    if not (MIN_UNIQUE_SKUS <= unique_skus <= MAX_UNIQUE_SKUS):
        raise ValueError(
            f"Số lượng SKU phân biệt phải trong đoạn [{MIN_UNIQUE_SKUS}, {MAX_UNIQUE_SKUS}], "
            f"hiện có {unique_skus}."
        )

    min_expires = min(row.expires_at for row in rows)
    expected_min_expires = as_of_date + timedelta(days=1)
    if min_expires != expected_min_expires:
        raise ValueError(
            f"Ngày hạn dùng nhỏ nhất ({min_expires}) chưa khớp as_of + 1 ngày "
            f"({expected_min_expires})."
        )

    red_lots = 0
    red_offset_one = 0
    yellow_lots = 0
    green_lots = 0
    depleted_near_expiry = 0

    for idx, row in enumerate(rows, start=2):
        offset = (row.expires_at - as_of_date).days
        if offset < 1:
            raise ValueError(
                f"Dòng {idx}: Lô '{row.lot_code}' có offset={offset} (< 1) "
                f"so với ngày {as_of_date}."
            )
        if row.quantity > 0:
            if 1 <= offset <= 3:
                red_lots += 1
                if offset == 1:
                    red_offset_one += 1
            elif 4 <= offset <= 7:
                yellow_lots += 1
            else:
                green_lots += 1
        else:
            if 1 <= offset <= 3:
                depleted_near_expiry += 1

    multi_lot_skus = sum(1 for exp_set in sku_active_expiries.values() if len(exp_set) >= 2)
    if multi_lot_skus < MIN_MULTI_LOT_SKUS:
        raise ValueError(
            f"Cần ít nhất {MIN_MULTI_LOT_SKUS} SKU có từ 2 lô còn hàng khác hạn dùng, "
            f"hiện có {multi_lot_skus}."
        )
    if red_lots < MIN_RED_LOTS:
        raise ValueError(
            f"Cần ít nhất {MIN_RED_LOTS} lô Đỏ (1..3 ngày, còn hàng), hiện có {red_lots}."
        )
    if red_offset_one < 1:
        raise ValueError(
            "Cần ít nhất 1 lô Đỏ còn hàng có hạn dùng đúng bằng as_of + 1 ngày (offset == 1)."
        )
    if yellow_lots < MIN_YELLOW_LOTS:
        raise ValueError(
            f"Cần ít nhất {MIN_YELLOW_LOTS} lô Vàng (4..7 ngày, còn hàng), hiện có {yellow_lots}."
        )
    if green_lots < MIN_GREEN_LOTS:
        raise ValueError(
            f"Cần ít nhất {MIN_GREEN_LOTS} lô Xanh (> 7 ngày, còn hàng), hiện có {green_lots}."
        )
    if depleted_near_expiry < MIN_DEPLETED_NEAR_EXPIRY_LOTS:
        raise ValueError(
            f"Cần ít nhất {MIN_DEPLETED_NEAR_EXPIRY_LOTS} lô cận date (1..3 ngày) "
            f"có quantity == 0, hiện có {depleted_near_expiry}."
        )


def serialize_rows_lf(rows: list[InventoryRow]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(EXPECTED_HEADERS)
    for row in rows:
        writer.writerow(
            [
                row.sku,
                row.name,
                row.category,
                row.unit,
                str(row.price),
                row.lot_code,
                str(row.quantity),
                row.received_at.isoformat(),
                row.expires_at.isoformat(),
            ]
        )
    return buffer.getvalue().encode("utf-8")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Làm mới hoặc kiểm tra ngày hạn sử dụng bộ dữ liệu mẫu CSV theo ngày UTC+7."
    )
    parser.add_argument(
        "--file",
        type=Path,
        default=default_csv_path(),
        help="Đường dẫn tới tệp CSV dữ liệu mẫu.",
    )
    parser.add_argument(
        "--as-of",
        dest="as_of",
        default=None,
        help="Ngày chuẩn YYYY-MM-DD (mặc định: ngày hiện tại theo UTC+7).",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Chỉ kiểm tra toàn bộ ràng buộc CSV và ngày neo mà không ghi đè tệp.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    configure_console_streams()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.as_of is not None:
            as_of_date = parse_iso_date(args.as_of, "--as-of")
        else:
            as_of_date = datetime.now(UTC_PLUS_7).date()

        csv_path: Path = args.file
        rows = load_inventory_rows(csv_path, strict_encoding_check=args.check)
        if not rows:
            raise ValueError("Tệp CSV không có dòng dữ liệu nào.")

        if args.check:
            validate_dataset(rows, as_of_date)
            msg = (
                f"Hợp lệ: {len(rows)} dòng lô hàng hoàn toàn khớp ngày neo "
                f"{as_of_date.isoformat()}."
            )
        else:
            current_anchor = min(row.expires_at for row in rows) - timedelta(days=1)
            validate_dataset(rows, current_anchor)

            shift_days = (as_of_date - current_anchor).days
            delta = timedelta(days=shift_days)
            shifted_rows = [
                InventoryRow(
                    sku=row.sku,
                    name=row.name,
                    category=row.category,
                    unit=row.unit,
                    price=row.price,
                    lot_code=row.lot_code,
                    quantity=row.quantity,
                    received_at=row.received_at + delta,
                    expires_at=row.expires_at + delta,
                )
                for row in rows
            ]

            validate_dataset(shifted_rows, as_of_date)
            csv_path.write_bytes(serialize_rows_lf(shifted_rows))
            msg = (
                f"Đã làm mới {len(shifted_rows)} dòng lô hàng theo ngày "
                f"{as_of_date.isoformat()} (dịch {shift_days:+d} ngày)."
            )
    except ValueError as exc:
        safe_print(f"Lỗi kiểm tra dữ liệu mẫu: {exc}", file=sys.stderr)
        return 1

    safe_print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
