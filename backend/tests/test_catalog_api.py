"""Kiểm thử danh mục sản phẩm công khai: giá, tình trạng còn hàng, tìm kiếm và lọc nhóm."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Lot, Product
from app.services.seed_service import resolve_store_today
from tests.auth_helpers import make_app


def _add_product(db: Session, sku: str, name: str, category: str, price: int) -> None:
    db.add(Product(sku=sku, name=name, category=category, unit="gói 300g", price=price))
    db.flush()


def _add_lot(db: Session, sku: str, quantity: int, expires: date, code: str) -> None:
    received = expires - timedelta(days=10)
    db.add(Lot(lot_code=code, sku=sku, quantity=quantity, received_at=received, expires_at=expires))


def test_catalog_is_public_and_reports_price_and_stock(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    today = resolve_store_today("Asia/Ho_Chi_Minh")
    with Session(bind=engine) as db:
        _add_product(db, "A-1", "Cải ngọt hữu cơ", "Rau ăn lá", 28000)
        _add_product(db, "A-2", "Rau muống", "Rau ăn lá", 15000)
        _add_product(db, "A-3", "Táo Fuji", "Trái cây", 65000)
        _add_product(db, "A-4", "Chuối", "Trái cây", 30000)
        _add_lot(db, "A-1", 5, today + timedelta(days=3), "L1")
        _add_lot(db, "A-2", 0, today + timedelta(days=3), "L2")  # hết hàng
        _add_lot(db, "A-3", 9, today - timedelta(days=1), "L3")  # đã hết hạn
        _add_lot(db, "A-4", 2, today, "L4")  # hết hạn hôm nay vẫn bán được
        db.commit()

    with TestClient(app) as client:
        resp = client.get("/api/v1/catalog")  # không cần token
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["categories"] == ["Rau ăn lá", "Trái cây"]
        stock = {item["sku"]: item["in_stock"] for item in data["items"]}
        assert stock == {"A-1": True, "A-2": False, "A-3": False, "A-4": True}
        cai = next(i for i in data["items"] if i["sku"] == "A-1")
        assert cai["price"] == 28000 and "quantity" not in cai


def test_catalog_search_and_category_filter(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    with Session(bind=engine) as db:
        _add_product(db, "A-1", "Cải bó xôi hữu cơ", "Rau ăn lá", 38000)
        _add_product(db, "A-2", "Táo Fuji", "Trái cây", 65000)
        db.commit()

    with TestClient(app) as client:
        by_name = client.get("/api/v1/catalog", params={"search": "CẢI BÓ"}).json()["data"]
        assert [i["sku"] for i in by_name["items"]] == ["A-1"]
        assert by_name["categories"] == ["Rau ăn lá", "Trái cây"]

        by_cat = client.get("/api/v1/catalog", params={"category": "trái cây"}).json()["data"]
        assert [i["sku"] for i in by_cat["items"]] == ["A-2"]

        empty = client.get("/api/v1/catalog", params={"search": "không có"}).json()["data"]
        assert empty["items"] == []


def test_seeded_sample_data_has_prices_for_every_product(tmp_path: Path) -> None:
    from app.services.seed_service import seed_sample_inventory_if_empty  # noqa: PLC0415

    app, engine = make_app(tmp_path)
    with Session(bind=engine) as db:
        seed_sample_inventory_if_empty(db)

    with TestClient(app) as client:
        items = client.get("/api/v1/catalog").json()["data"]["items"]
        assert len(items) == 68
        assert all(item["price"] > 0 for item in items)
