"""Kiểm thử bất biến dữ liệu mẫu CSV hữu cơ và công cụ dịch ngày lũy đẳng."""

import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_CSV_PATH = REPO_ROOT / "sample-data" / "organic_inventory_sample.csv"
REFRESH_SCRIPT_PATH = REPO_ROOT / "scripts" / "refresh_sample_dates.py"

EXPECTED_CSV_COLUMNS: list[str] = [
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


def _parse_strict_iso_date(raw_value: str) -> date:
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_value), (
        f"Ngày tháng phải theo định dạng YYYY-MM-DD: {raw_value!r}"
    )
    return date.fromisoformat(raw_value)


def test_organic_inventory_csv_invariants_and_fefo_buckets() -> None:
    """Kiểm tra đầy đủ bất biến cấu trúc, giá/số lượng và các nhóm hạn dùng FEFO."""
    assert SAMPLE_CSV_PATH.is_file(), f"Không tìm thấy tệp dữ liệu mẫu: {SAMPLE_CSV_PATH}"
    raw_bytes = SAMPLE_CSV_PATH.read_bytes()
    assert not raw_bytes.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw_bytes

    with SAMPLE_CSV_PATH.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == EXPECTED_CSV_COLUMNS, (
            f"Thứ tự 9 cột CSV không đúng hợp đồng: {reader.fieldnames}"
        )
        rows = list(reader)

    total_rows = len(rows)
    assert 84 <= total_rows <= 92, (
        f"Tổng số dòng lô hàng phải từ 84 đến 92, thực tế: {total_rows}"
    )

    sku_attributes: dict[str, tuple[str, str, str, int]] = {}
    in_stock_lots_by_sku: dict[str, list[date]] = defaultdict(list)
    seen_lot_codes: set[str] = set()
    parsed_lots: list[tuple[str, int, date, date]] = []

    for idx, row in enumerate(rows, start=2):
        sku = (row["sku"] or "").strip()
        name = (row["name"] or "").strip()
        category = (row["category"] or "").strip()
        unit = (row["unit"] or "").strip()
        lot_code = (row["lot_code"] or "").strip()
        raw_price = (row["price"] or "").strip()
        raw_qty = (row["quantity"] or "").strip()

        assert sku and name and category and unit and lot_code, (
            f"Dòng {idx} có trường định danh bị trống: {row}"
        )
        assert lot_code not in seen_lot_codes, f"Trùng mã lô lot_code {lot_code!r} tại dòng {idx}"
        seen_lot_codes.add(lot_code)

        assert re.fullmatch(r"\d+", raw_price), (
            f"Giá bán tại dòng {idx} phải là số nguyên dương: {raw_price!r}"
        )
        price = int(raw_price)
        assert price > 0, f"Giá bán tại dòng {idx} phải lớn hơn 0"

        assert re.fullmatch(r"\d+", raw_qty), (
            f"Số lượng tồn tại dòng {idx} phải là số nguyên không âm: {raw_qty!r}"
        )
        quantity = int(raw_qty)
        assert quantity >= 0

        received_at = _parse_strict_iso_date((row["received_at"] or "").strip())
        expires_at = _parse_strict_iso_date((row["expires_at"] or "").strip())
        assert received_at <= expires_at, (
            f"Dòng {idx} có received_at ({received_at}) lớn hơn expires_at ({expires_at})"
        )

        attrs = (name, category, unit, price)
        if sku in sku_attributes:
            assert sku_attributes[sku] == attrs, (
                f"SKU {sku!r} tại dòng {idx} không đồng nhất thông tin gốc: "
                f"{attrs} != {sku_attributes[sku]}"
            )
        else:
            sku_attributes[sku] = attrs

        if quantity > 0:
            in_stock_lots_by_sku[sku].append(expires_at)

        parsed_lots.append((sku, quantity, received_at, expires_at))

    unique_skus = len(sku_attributes)
    assert 60 <= unique_skus <= 80, (
        f"Số lượng SKU phân biệt phải từ 60 đến 80, thực tế: {unique_skus}"
    )

    anchor_date = min(exp for _, _, _, exp in parsed_lots) - timedelta(days=1)

    red_lots = 0
    has_offset_one_in_stock = False
    yellow_lots = 0
    green_lots = 0
    depleted_near_expiry_lots = 0

    for _, quantity, _, expires_at in parsed_lots:
        offset_days = (expires_at - anchor_date).days
        assert offset_days >= 1, f"Mọi lô phải có offset >= 1, thực tế: {offset_days}"
        if 1 <= offset_days <= 3:
            if quantity > 0:
                red_lots += 1
                if offset_days == 1:
                    has_offset_one_in_stock = True
            else:
                depleted_near_expiry_lots += 1
        elif 4 <= offset_days <= 7 and quantity > 0:
            yellow_lots += 1
        elif offset_days > 7 and quantity > 0:
            green_lots += 1

    multi_lot_in_stock_skus = sum(
        1
        for exp_dates in in_stock_lots_by_sku.values()
        if len(exp_dates) >= 2 and len(set(exp_dates)) >= 2
    )

    assert multi_lot_in_stock_skus >= 12, (
        "Cần tối thiểu 12 SKU đa lô còn hàng có hạn dùng khác nhau, "
        f"thực tế: {multi_lot_in_stock_skus}"
    )
    assert red_lots >= 10, f"Cần tối thiểu 10 lô Đỏ (1..3 ngày còn hàng), thực tế: {red_lots}"
    assert has_offset_one_in_stock, "Phải có ít nhất 1 lô Đỏ còn hàng ở sát hạn offset == 1"
    assert yellow_lots >= 12, (
        f"Cần tối thiểu 12 lô Vàng (4..7 ngày còn hàng), thực tế: {yellow_lots}"
    )
    assert green_lots >= 40, f"Cần tối thiểu 40 lô Xanh (>7 ngày còn hàng), thực tế: {green_lots}"
    assert depleted_near_expiry_lots >= 2, (
        "Cần tối thiểu 2 lô cận hạn (1..3 ngày) có quantity == 0, "
        f"thực tế: {depleted_near_expiry_lots}"
    )


def test_refresh_sample_dates_cli_idempotency_and_check_mode(tmp_path: Path) -> None:
    """Kiểm tra refresh_sample_dates.py trên bản sao tạm: lũy đẳng byte-identical và cờ --check."""
    assert REFRESH_SCRIPT_PATH.is_file(), f"Thiếu script làm mới ngày: {REFRESH_SCRIPT_PATH}"
    original_sha256 = hashlib.sha256(SAMPLE_CSV_PATH.read_bytes()).hexdigest()

    tmp_csv = tmp_path / "organic_inventory_sample.csv"
    shutil.copyfile(SAMPLE_CSV_PATH, tmp_csv)

    first_run = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-15",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert first_run.returncode == 0, f"Chạy dịch ngày lần 1 thất bại:\n{first_run.stderr}"
    first_bytes = tmp_csv.read_bytes()
    assert not first_bytes.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in first_bytes

    with tmp_csv.open("r", encoding="utf-8", newline="") as handle:
        shifted_rows = list(csv.DictReader(handle))
    min_expires = min(date.fromisoformat(r["expires_at"]) for r in shifted_rows)
    assert min_expires == date(2030, 6, 16)

    second_run = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-15",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert second_run.returncode == 0, f"Chạy dịch ngày lần 2 thất bại:\n{second_run.stderr}"
    second_bytes = tmp_csv.read_bytes()
    assert second_bytes == first_bytes, "Script dịch ngày phải lũy đẳng tuyệt đối từng byte"

    check_ok = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-15",
            "--check",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert check_ok.returncode == 0, (
        f"--check đúng ngày neo phải trả exit 0:\n{check_ok.stdout}\n{check_ok.stderr}"
    )

    check_drifted = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-20",
            "--check",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert check_drifted.returncode == 1, (
        f"--check lệch ngày neo phải trả exit 1, thực tế: {check_drifted.returncode}"
    )
    assert tmp_csv.read_bytes() == first_bytes, "Chế độ --check không được tự ý ghi đè CSV"

    cp1252_env = os.environ.copy()
    cp1252_env["PYTHONIOENCODING"] = "cp1252"
    cp1252_refresh = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-15",
        ],
        cwd=REPO_ROOT,
        env=cp1252_env,
        capture_output=True,
        check=False,
    )
    assert cp1252_refresh.returncode == 0, (
        "refresh_sample_dates.py thất bại dưới PYTHONIOENCODING=cp1252:\n"
        f"{cp1252_refresh.stderr.decode('cp1252', errors='replace')}"
    )
    assert tmp_csv.read_bytes() == first_bytes

    cp1252_check = subprocess.run(
        [
            sys.executable,
            str(REFRESH_SCRIPT_PATH),
            "--file",
            str(tmp_csv),
            "--as-of",
            "2030-06-15",
            "--check",
        ],
        cwd=REPO_ROOT,
        env=cp1252_env,
        capture_output=True,
        check=False,
    )
    assert cp1252_check.returncode == 0, (
        "refresh_sample_dates.py --check thất bại dưới PYTHONIOENCODING=cp1252:\n"
        f"{cp1252_check.stderr.decode('cp1252', errors='replace')}"
    )

    after_sha256 = hashlib.sha256(SAMPLE_CSV_PATH.read_bytes()).hexdigest()
    assert after_sha256 == original_sha256, "Bài kiểm thử không được chạm tới CSV mẫu gốc"
