"""Kiểm thử API xuất tồn kho theo SKU và danh sách lô cận date ra tệp CSV."""

from __future__ import annotations

import csv
import io
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import database
from app.config import Settings
from app.main import create_app
from app.models import Base, Lot, Product
from app.services.seed_service import resolve_store_today
from tests.auth_helpers import login, make_user, owner_headers

STOCK_URL = "/api/v1/inventory/export/stock"
NEAR_EXPIRY_URL = "/api/v1/inventory/export/near-expiry"


def _make_isolated_app(tmp_path: Path, db_name: str):
    db_url = f"sqlite:///{(tmp_path / db_name).as_posix()}"
    engine = database.get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    app = create_app(Settings(DATABASE_URL=db_url, ENVIRONMENT="development"))
    return app, engine


def _parse_csv(raw: bytes) -> list[list[str]]:
    assert raw.startswith(b"\xef\xbb\xbf"), "Tệp CSV phải có UTF-8 BOM để Excel đọc đúng tiếng Việt"
    return list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))


def _seed(engine) -> None:
    """Tạo dữ liệu mẫu bao phủ đủ các nhóm hạn dùng so với ngày hôm nay của cửa hàng."""
    today = resolve_store_today("Asia/Ho_Chi_Minh")
    with Session(bind=engine) as db:
        rau = Product(sku="RAU-01", name="Cải bó xôi", category="Rau", unit="gói", price=38000)
        tao = Product(sku="TAO-01", name="Táo hữu cơ", category="Trái cây", unit="kg", price=95000)
        sua = Product(sku="SUA-01", name="Sữa hạt", category="Đồ uống", unit="hộp", price=59000)
        bad = Product(sku="BAD-01", name='=HYPERLINK("x")', category="Khác", unit="cái", price=1000)
        db.add_all([rau, tao, sua, bad])
        db.flush()
        db.add_all(
            [
                # Đã quá hạn nhưng còn hàng
                Lot(lot_code="L-OVERDUE", sku="RAU-01", product_id=rau.id, quantity=4,
                    received_at=today - timedelta(days=6), expires_at=today - timedelta(days=1)),
                # Khẩn cấp: còn 2 ngày
                Lot(lot_code="L-URGENT", sku="RAU-01", product_id=rau.id, quantity=10,
                    received_at=today - timedelta(days=2), expires_at=today + timedelta(days=2)),
                # Cảnh báo: còn 6 ngày
                Lot(lot_code="L-WARN", sku="TAO-01", product_id=tao.id, quantity=7,
                    received_at=today, expires_at=today + timedelta(days=6)),
                # An toàn: còn 8 ngày -> không vào danh sách cận date
                Lot(lot_code="L-SAFE", sku="TAO-01", product_id=tao.id, quantity=20,
                    received_at=today, expires_at=today + timedelta(days=8)),
                # Đã hết hàng dù sắp hết hạn -> không vào danh sách cận date
                Lot(lot_code="L-EMPTY", sku="SUA-01", product_id=sua.id, quantity=0,
                    received_at=today - timedelta(days=3), expires_at=today + timedelta(days=1)),
                # Lô có SKU chưa có trong danh mục
                Lot(lot_code="L-ORPHAN", sku="LE-99", product_id=None, quantity=3,
                    received_at=today, expires_at=today + timedelta(days=30)),
            ]
        )
        db.commit()


def test_export_stock_by_sku_aggregates_and_lists_out_of_stock(tmp_path: Path) -> None:
    app, engine = _make_isolated_app(tmp_path, "export_stock.sqlite3")
    _seed(engine)
    today = resolve_store_today("Asia/Ho_Chi_Minh")

    with TestClient(app) as client:
        resp = client.get(STOCK_URL, headers=owner_headers(client, engine))
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/csv")
        assert f"ton-kho-theo-sku-{today.isoformat()}.csv" in resp.headers["content-disposition"]

        rows = _parse_csv(resp.content)
        assert rows[0][0] == "Mã SKU"
        by_sku = {row[0]: row for row in rows[1:]}
        assert set(by_sku) == {"BAD-01", "LE-99", "RAU-01", "SUA-01", "TAO-01"}

        rau = by_sku["RAU-01"]
        assert rau[5] == "14"  # Tổng tồn
        assert rau[6] == "4"  # Tồn đã quá hạn
        assert rau[7] == "2"  # Số lô còn hàng
        # Số lô theo 4 nhóm: đã quá hạn, khẩn cấp, sắp hết hạn, an toàn
        assert rau[8:12] == ["1", "1", "0", "0"]
        assert rau[12] == (today - timedelta(days=1)).isoformat()
        assert rau[13] == "-1"

        assert by_sku["TAO-01"][5] == "27"
        assert by_sku["TAO-01"][8:12] == ["0", "0", "1", "1"]
        assert by_sku["SUA-01"][5] == "0"
        assert by_sku["SUA-01"][8:12] == ["0", "0", "0", "0"]
        assert by_sku["SUA-01"][12] == ""
        assert by_sku["LE-99"][8:12] == ["0", "0", "0", "1"]
        assert "Tình trạng" not in rows[0]

        # Chặn CSV injection: tên bắt đầu bằng '=' phải được thêm dấu nháy đơn
        assert by_sku["BAD-01"][1].startswith("'=")


def test_export_near_expiry_filters_and_orders_fefo(tmp_path: Path) -> None:
    app, engine = _make_isolated_app(tmp_path, "export_near.sqlite3")
    _seed(engine)

    with TestClient(app) as client:
        make_user(engine, "staff@test.vn", "staff")
        resp = client.get(NEAR_EXPIRY_URL, headers=login(client, "staff@test.vn"))
        assert resp.status_code == 200

        rows = _parse_csv(resp.content)
        assert rows[0][0] == "Mã lô"
        lot_codes = [row[0] for row in rows[1:]]
        # Chỉ lô còn hàng trong 7 ngày (kể cả quá hạn), xếp hạn sớm nhất trước
        assert lot_codes == ["L-OVERDUE", "L-URGENT", "L-WARN"]
        statuses = [row[9] for row in rows[1:]]
        assert statuses[0] == "Đã quá hạn"
        assert statuses[1].startswith("Khẩn cấp")
        assert statuses[2].startswith("Sắp hết hạn")
        assert rows[1][8] == "-1"


def test_export_empty_database_returns_header_only(tmp_path: Path) -> None:
    app, engine = _make_isolated_app(tmp_path, "export_empty.sqlite3")

    with TestClient(app) as client:
        headers = owner_headers(client, engine)
        for url in (STOCK_URL, NEAR_EXPIRY_URL):
            resp = client.get(url, headers=headers)
            assert resp.status_code == 200
            assert len(_parse_csv(resp.content)) == 1


def test_export_rbac_blocks_anonymous_and_customer(tmp_path: Path) -> None:
    app, engine = _make_isolated_app(tmp_path, "export_rbac.sqlite3")

    with TestClient(app) as client:
        make_user(engine, "customer@test.vn", "customer")
        customer = login(client, "customer@test.vn")
        for url in (STOCK_URL, NEAR_EXPIRY_URL):
            assert client.get(url).status_code == 401
            assert client.get(url, headers=customer).status_code == 403
