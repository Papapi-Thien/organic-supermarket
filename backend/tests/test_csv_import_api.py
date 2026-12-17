"""Kiểm thử API nhập nhanh danh mục SKU & lô hàng từ tệp CSV theo cơ chế all-or-nothing."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import database
from app.config import Settings
from app.main import create_app
from app.models import Base, Lot, Product
from app.services.seed_service import DEFAULT_SAMPLE_CSV_PATH
from tests.auth_helpers import login, make_user, owner_headers


def _make_isolated_app(tmp_path: Path, db_name: str):
    db_file = tmp_path / db_name
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = database.get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    app = create_app(Settings(DATABASE_URL=db_url, ENVIRONMENT="development"))
    return app, engine


def test_import_sample_csv_68_skus_and_idempotent_reimport(tmp_path: Path) -> None:
    """Nhập tệp mẫu 68 SKU / 88 lô thành công và nhập lại lần 2 không lỗi trùng."""
    app, engine = _make_isolated_app(tmp_path, "csv_sample.sqlite3")
    csv_bytes = DEFAULT_SAMPLE_CSV_PATH.read_bytes()

    with TestClient(app) as client:
        headers = owner_headers(client, engine)

        first = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("organic_inventory_sample.csv", csv_bytes, "text/csv")},
        )
        assert first.status_code == 200
        data1 = first.json()["data"]
        assert data1["total_rows"] == 88
        assert data1["products_created"] == 68
        assert data1["products_updated"] == 0
        assert data1["lots_created"] == 88
        assert data1["lots_skipped"] == 0

        # Nhập lại lần 2: 68 SKU được cập nhật, 88 lô cũ được bỏ qua
        second = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("organic_inventory_sample.csv", csv_bytes, "text/csv")},
        )
        assert second.status_code == 200
        data2 = second.json()["data"]
        assert data2["total_rows"] == 88
        assert data2["products_created"] == 0
        assert data2["products_updated"] == 68
        assert data2["lots_created"] == 0
        assert data2["lots_skipped"] == 88

    with Session(bind=engine) as db:
        assert db.scalar(select(func.count(Product.id))) == 68
        assert db.scalar(select(func.count(Lot.id))) == 88


def test_import_products_only_csv_with_utf8_bom(tmp_path: Path) -> None:
    """Nhập tệp CSV chỉ có 5 cột sản phẩm (có UTF-8 BOM như xuất từ Excel)."""
    app, engine = _make_isolated_app(tmp_path, "csv_products_only.sqlite3")
    csv_content = (
        "\ufeffsku,name,category,unit,price\n"
        "org-new-001,Cải kale hữu cơ,Rau ăn lá,gói 250g,42000\n"
        "ORG-NEW-002,Sữa yến mạch hữu cơ,Sữa hạt và Đồ uống,hộp 1L,79000\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        make_user(engine, "staff@test.vn", "staff")
        headers = login(client, "staff@test.vn")
        resp = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("products.csv", csv_content, "text/csv")},
        )
        assert resp.status_code == 200
        summary = resp.json()["data"]
        assert summary == {
            "total_rows": 2,
            "products_created": 2,
            "products_updated": 0,
            "lots_created": 0,
            "lots_skipped": 0,
        }

    with Session(bind=engine) as db:
        skus = set(db.scalars(select(Product.sku)).all())
        assert skus == {"ORG-NEW-001", "ORG-NEW-002"}


def test_import_all_or_nothing_rollback_on_single_invalid_row(tmp_path: Path) -> None:
    """All-or-nothing: chỉ cần 1 dòng lỗi là hủy toàn bộ, không lưu bất kỳ dòng nào."""
    app, engine = _make_isolated_app(tmp_path, "csv_rollback.sqlite3")
    csv_content = (
        "sku,name,category,unit,price,lot_code,quantity,received_at,expires_at\n"
        "ORG-OK-001,Rau mầm hữu cơ,Rau ăn lá,hộp 200g,35000,LOT-OK-1,10,2026-12-01,2026-12-10\n"
        "ORG-BAD-002,Táo hữu cơ,Trái cây,kg,-5000,LOT-BAD-2,5,2026-12-10,2026-12-05\n"
    ).encode("utf-8")

    with TestClient(app) as client:
        headers = owner_headers(client, engine)
        resp = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("bad_rows.csv", csv_content, "text/csv")},
        )
        assert resp.status_code == 422
        body = resp.json()
        assert "hủy" in body["detail"].lower()
        assert len(body["errors"]) == 1
        assert body["errors"][0]["row"] == 3
        assert body["errors"][0]["sku"] == "ORG-BAD-002"

    # Đảm bảo cả dòng 1 hợp lệ (ORG-OK-001 / LOT-OK-1) cũng KHÔNG được lưu
    with Session(bind=engine) as db:
        assert db.scalar(select(func.count(Product.id))) == 0
        assert db.scalar(select(func.count(Lot.id))) == 0


def test_import_csv_rejects_missing_columns_and_non_csv(tmp_path: Path) -> None:
    """Từ chối file sai đuôi hoặc thiếu cột bắt buộc."""
    app, engine = _make_isolated_app(tmp_path, "csv_invalid_format.sqlite3")

    with TestClient(app) as client:
        headers = owner_headers(client, engine)

        bad_ext = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("data.xlsx", b"abc", "application/octet-stream")},
        )
        assert bad_ext.status_code == 400

        missing_col = client.post(
            "/api/v1/inventory/import-csv",
            headers=headers,
            files={"file": ("missing.csv", b"sku,name\nA1,Test\n", "text/csv")},
        )
        assert missing_col.status_code == 422
        assert "category" in missing_col.json()["detail"]


def test_import_csv_rbac_blocks_anonymous_and_customer(tmp_path: Path) -> None:
    """Chặn người chưa đăng nhập (401) và khách hàng (403)."""
    app, engine = _make_isolated_app(tmp_path, "csv_rbac.sqlite3")
    csv_bytes = b"sku,name,category,unit,price\nSKU-1,Test,Rau,goi,10000\n"

    with TestClient(app) as client:
        anon = client.post(
            "/api/v1/inventory/import-csv",
            files={"file": ("test.csv", csv_bytes, "text/csv")},
        )
        assert anon.status_code == 401

        make_user(engine, "customer@test.vn", "customer")
        cust_hdrs = login(client, "customer@test.vn")
        cust = client.post(
            "/api/v1/inventory/import-csv",
            headers=cust_hdrs,
            files={"file": ("test.csv", csv_bytes, "text/csv")},
        )
        assert cust.status_code == 403
