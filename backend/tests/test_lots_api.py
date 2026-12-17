"""Kiểm thử 8 ca biên Vùng Rủi Ro Cao cho phân hệ Lô hàng (FEFO, hạn dùng, RLS/CHECK)."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import database
from app.config import Settings, get_settings
from app.main import create_app
from app.models import Base, Lot, Product
from app.security import create_access_token
from app.services.lot_service import classify_expiry, create_lot, list_lots
from app.services.seed_service import (
    DEFAULT_SAMPLE_CSV_PATH,
    resolve_store_today,
    seed_sample_inventory_if_empty,
)
from tests.auth_helpers import owner_headers
from tests.conftest import REPO_ROOT


def _make_isolated_app(tmp_path: Path, db_name: str = "lots_test.sqlite3"):
    """Tạo ứng dụng FastAPI gắn SQLite tạm trong tmp_path và khởi tạo bảng tường minh."""
    db_file = tmp_path / db_name
    db_url = f"sqlite:///{db_file.as_posix()}"
    engine = database.get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    app = create_app(Settings(DATABASE_URL=db_url, ENVIRONMENT="development"))
    return app, engine


def test_edge_1_colour_thresholds_exact_boundaries(tmp_path: Path) -> None:
    """Ca biên 1: Kiểm tra ranh giới chính xác 3 vs 4 ngày và 7 vs 8 ngày (quantity > 0)."""
    today = date(2026, 12, 5)
    assert classify_expiry(today + timedelta(days=3), today, quantity=5) == (3, "urgent")
    assert classify_expiry(today + timedelta(days=4), today, quantity=5) == (4, "warning")
    assert classify_expiry(today + timedelta(days=7), today, quantity=5) == (7, "warning")
    assert classify_expiry(today + timedelta(days=8), today, quantity=5) == (8, "safe")

    app, _engine = _make_isolated_app(tmp_path, "edge1.sqlite3")
    store_today = resolve_store_today("Asia/Ho_Chi_Minh")
    with TestClient(app) as client:
        client.headers.update(owner_headers(client, _engine))
        for offset, expected_status in (
            (3, "urgent"),
            (4, "warning"),
            (7, "warning"),
            (8, "safe"),
        ):
            resp = client.post(
                "/api/v1/lots",
                json={
                    "sku": f"EDGE-{offset}",
                    "quantity": 10,
                    "expires_at": (store_today + timedelta(days=offset)).isoformat(),
                },
            )
            assert resp.status_code == 201
            body = resp.json()["data"]
            assert body["days_remaining"] == offset
            assert body["expiry_status"] == expected_status

        list_resp = client.get("/api/v1/lots")
        assert list_resp.status_code == 200
        data = list_resp.json()["data"]
        assert data["today"] == store_today.isoformat()
        assert data["counts"] == {
            "all": 4,
            "urgent": 1,
            "warning": 2,
            "safe": 1,
            "depleted": 0,
        }


def test_edge_2_today_allowed_past_blocked_and_existing_overdue_urgent(tmp_path: Path) -> None:
    """Ca biên 2: Cho nhập ngày hôm nay (đỏ), chặn ngày quá khứ (422), lô cũ quá hạn vẫn đỏ."""
    app, engine = _make_isolated_app(tmp_path, "edge2.sqlite3")
    store_today = resolve_store_today("Asia/Ho_Chi_Minh")

    with Session(bind=engine) as db:
        db.add(
            Lot(
                lot_code="LOT-OLD-OVERDUE",
                sku="OLD-SKU-01",
                product_id=None,
                quantity=5,
                received_at=store_today - timedelta(days=5),
                expires_at=store_today - timedelta(days=2),
            )
        )
        db.commit()

    with TestClient(app) as client:
        client.headers.update(owner_headers(client, engine))
        today_resp = client.post(
            "/api/v1/lots",
            json={
                "sku": "TODAY-SKU",
                "quantity": 6,
                "expires_at": store_today.isoformat(),
            },
        )
        assert today_resp.status_code == 201
        today_lot = today_resp.json()["data"]
        assert today_lot["days_remaining"] == 0
        assert today_lot["expiry_status"] == "urgent"

        past_resp = client.post(
            "/api/v1/lots",
            json={
                "sku": "PAST-SKU",
                "quantity": 6,
                "expires_at": (store_today - timedelta(days=1)).isoformat(),
            },
        )
        assert past_resp.status_code == 422
        assert past_resp.json()["detail"] == "Ngày hết hạn không được trước hôm nay."

        list_resp = client.get("/api/v1/lots")
        assert list_resp.status_code == 200
        items = list_resp.json()["data"]["items"]
        assert len(items) == 2
        assert items[0]["lot_code"] == "LOT-OLD-OVERDUE"
        assert items[0]["days_remaining"] == -2
        assert items[0]["expiry_status"] == "urgent"
        assert items[1]["sku"] == "TODAY-SKU"
        assert items[1]["days_remaining"] == 0


def test_edge_3_depleted_near_expiry_not_flagged_urgent_and_sorted_last(tmp_path: Path) -> None:
    """Ca biên 3: Lô quantity == 0 sát hạn vào nhóm depleted, không cộng vào đỏ và nằm cuối."""
    app, engine = _make_isolated_app(tmp_path, "edge3.sqlite3")
    store_today = resolve_store_today("Asia/Ho_Chi_Minh")

    with Session(bind=engine) as db:
        db.add_all(
            [
                Lot(
                    lot_code="LOT-DEPLETED-1",
                    sku="DEP-01",
                    quantity=0,
                    received_at=store_today - timedelta(days=2),
                    expires_at=store_today + timedelta(days=1),
                ),
                Lot(
                    lot_code="LOT-SAFE-1",
                    sku="SAFE-01",
                    quantity=20,
                    received_at=store_today,
                    expires_at=store_today + timedelta(days=15),
                ),
                Lot(
                    lot_code="LOT-URGENT-1",
                    sku="URG-01",
                    quantity=4,
                    received_at=store_today,
                    expires_at=store_today + timedelta(days=2),
                ),
            ]
        )
        db.commit()

    with TestClient(app) as client:
        client.headers.update(owner_headers(client, engine))
        resp = client.get("/api/v1/lots")
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["counts"] == {
            "all": 3,
            "urgent": 1,
            "warning": 0,
            "safe": 1,
            "depleted": 1,
        }
        lot_codes = [item["lot_code"] for item in data["items"]]
        assert lot_codes == ["LOT-URGENT-1", "LOT-SAFE-1", "LOT-DEPLETED-1"]
        assert data["items"][-1]["expiry_status"] == "depleted"

        urgent_only = client.get("/api/v1/lots?status=urgent").json()["data"]
        assert [item["lot_code"] for item in urgent_only["items"]] == ["LOT-URGENT-1"]
        assert urgent_only["counts"]["depleted"] == 1

        depleted_only = client.get("/api/v1/lots?status=depleted").json()["data"]
        assert [item["lot_code"] for item in depleted_only["items"]] == ["LOT-DEPLETED-1"]


def test_edge_4_double_validation_vietnamese_422_and_db_checks(tmp_path: Path) -> None:
    """Ca biên 4: Chặn dữ liệu sai bằng 422 tiếng Việt ở Pydantic và CHECK ở tầng DB."""
    app, engine = _make_isolated_app(tmp_path, "edge4.sqlite3")
    store_today = resolve_store_today("Asia/Ho_Chi_Minh")
    valid_date = (store_today + timedelta(days=5)).isoformat()

    invalid_payloads = [
        {"sku": "ORG-01", "quantity": 0, "expires_at": valid_date},
        {"sku": "ORG-01", "quantity": -5, "expires_at": valid_date},
        {"sku": "ORG-01", "quantity": 100001, "expires_at": valid_date},
        {"sku": "ORG-01", "quantity": "abc", "expires_at": valid_date},
        {"sku": "ORG-01", "quantity": True, "expires_at": valid_date},
        {"sku": "   ", "quantity": 5, "expires_at": valid_date},
        {"quantity": 5, "expires_at": valid_date},
        {"sku": "ORG-01", "quantity": 5, "expires_at": "not-a-date"},
        {"sku": "ORG-01", "quantity": 5, "expires_at": "2026-02-30"},
        {"sku": "ORG-01", "quantity": 5},
    ]

    with TestClient(app) as client:
        client.headers.update(owner_headers(client, engine))
        for payload in invalid_payloads:
            resp = client.post("/api/v1/lots", json=payload)
            assert resp.status_code == 422, f"Payload không hợp lệ phải trả 422: {payload}"
            detail = resp.json()["detail"]
            assert isinstance(detail, list) and detail
            for err_entry in detail:
                msg = err_entry["msg"]
                assert "Input should be" not in msg, f"Lộ thông báo tiếng Anh: {msg}"
                assert "Field required" not in msg, f"Lộ thông báo tiếng Anh: {msg}"
                assert "\u2014" not in msg

    with Session(bind=engine) as db:
        bad_records = [
            Lot(
                lot_code="LOT-BAD-QTY-NEG",
                sku="BAD-1",
                quantity=-1,
                received_at=store_today,
                expires_at=store_today + timedelta(days=2),
            ),
            Lot(
                lot_code="LOT-BAD-QTY-OVER",
                sku="BAD-2",
                quantity=100001,
                received_at=store_today,
                expires_at=store_today + timedelta(days=2),
            ),
            Lot(
                lot_code="LOT-BAD-SKU",
                sku="   ",
                quantity=1,
                received_at=store_today,
                expires_at=store_today + timedelta(days=2),
            ),
            Lot(
                lot_code="LOT-BAD-DATE",
                sku="BAD-3",
                quantity=1,
                received_at=store_today + timedelta(days=3),
                expires_at=store_today + timedelta(days=1),
            ),
        ]
        for bad_lot in bad_records:
            db.add(bad_lot)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()


def test_edge_5_and_6_multi_lot_fefo_and_known_vs_unknown_sku(tmp_path: Path) -> None:
    """Ca biên 5 và 6: Nhiều lô trùng SKU xếp FEFO, nhận cả SKU trong và ngoài danh mục."""
    app, engine = _make_isolated_app(tmp_path, "edge56.sqlite3")
    store_today = resolve_store_today("Asia/Ho_Chi_Minh")

    with Session(bind=engine) as db:
        db.add(
            Product(
                sku="ORG-RAU-001",
                name="Cải bó xôi hữu cơ Đà Lạt",
                category="Rau ăn lá",
                unit="gói 300g",
                price=38000,
            )
        )
        db.commit()

    with TestClient(app) as client:
        client.headers.update(owner_headers(client, engine))
        far_resp = client.post(
            "/api/v1/lots",
            json={
                "sku": "org-rau-001",
                "quantity": 20,
                "expires_at": (store_today + timedelta(days=10)).isoformat(),
            },
        )
        near_resp = client.post(
            "/api/v1/lots",
            json={
                "sku": "ORG-RAU-001",
                "quantity": 12,
                "expires_at": (store_today + timedelta(days=2)).isoformat(),
            },
        )
        custom_resp = client.post(
            "/api/v1/lots",
            json={
                "sku": "NAM-BO-MB4-01",
                "quantity": 8,
                "expires_at": (store_today + timedelta(days=5)).isoformat(),
            },
        )

        assert far_resp.status_code == 201
        assert near_resp.status_code == 201
        assert custom_resp.status_code == 201

        far_data = far_resp.json()["data"]
        near_data = near_resp.json()["data"]
        custom_data = custom_resp.json()["data"]

        assert far_data["lot_code"] != near_data["lot_code"]
        assert far_data["product_name"] == "Cải bó xôi hữu cơ Đà Lạt"
        assert near_data["product_name"] == "Cải bó xôi hữu cơ Đà Lạt"
        assert custom_data["product_name"] is None
        assert custom_data["expiry_status"] == "warning"

        filtered = client.get("/api/v1/lots?search=cải bó xôi").json()["data"]
        assert len(filtered["items"]) == 2
        assert filtered["items"][0]["lot_code"] == near_data["lot_code"]
        assert filtered["items"][1]["lot_code"] == far_data["lot_code"]


def test_edge_7_idempotent_seed_thread_safety_timezone_and_db_guards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ca biên 7: Nạp mẫu lũy đẳng (14/18/52/4), giữ nguyên CSV, an toàn đa luồng và guard prod."""
    original_csv_hash = hashlib.sha256(DEFAULT_SAMPLE_CSV_PATH.read_bytes()).hexdigest()

    seed_db_file = tmp_path / "seed_check.sqlite3"
    engine = database.get_engine(f"sqlite:///{seed_db_file.as_posix()}")
    Base.metadata.create_all(bind=engine)
    fixed_today = date(2026, 12, 5)

    with Session(bind=engine) as db:
        first_result = seed_sample_inventory_if_empty(db, today=fixed_today)
        second_result = seed_sample_inventory_if_empty(db, today=fixed_today)
        assert first_result == (68, 88)
        assert second_result == (0, 0)

        listed = list_lots(db, today=fixed_today)
        assert listed.counts.all == 88
        assert listed.counts.urgent == 14
        assert listed.counts.warning == 18
        assert listed.counts.safe == 52
        assert listed.counts.depleted == 4
        assert [item.expiry_status for item in listed.items[-4:]] == ["depleted"] * 4

    after_csv_hash = hashlib.sha256(DEFAULT_SAMPLE_CSV_PATH.read_bytes()).hexdigest()
    assert after_csv_hash == original_csv_hash

    race_db_file = tmp_path / "local_race.sqlite3"
    monkeypatch.setattr(database, "get_local_dev_sqlite_path", lambda: race_db_file)
    race_app = create_app(Settings(DATABASE_URL="", ENVIRONMENT="development"))

    with TestClient(race_app) as client:
        owner_login = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@auaufood.vn", "password": "Owner@12345"},
        )
        assert owner_login.status_code == 200
        client.headers.update(
            {"Authorization": f"Bearer {owner_login.json()['data']['access_token']}"}
        )

        def call_endpoint(idx: int) -> int:
            path = "/api/v1/lots" if idx % 2 == 0 else "/api/v1/products"
            return client.get(path).status_code

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(call_endpoint, range(8)))

        assert statuses == [200] * 8
        assert len(client.get("/api/v1/products").json()["data"]) == 68
        assert client.get("/api/v1/lots").json()["data"]["counts"]["all"] == 88

    prod_no_db_app = create_app(
        Settings(
            ENVIRONMENT="production",
            DATABASE_URL="",
            JWT_SECRET="production-safe-jwt-secret-key-over-32-chars",
            CORS_ORIGINS=["https://app.example.com"],
        )
    )
    prod_token = create_access_token(
        "1",
        "owner",
        settings=prod_no_db_app.dependency_overrides[get_settings](),
        sid=str(uuid.uuid4()),
    )
    with TestClient(prod_no_db_app) as prod_client:
        prod_resp = prod_client.get(
            "/api/v1/lots", headers={"Authorization": f"Bearer {prod_token}"}
        )
        assert prod_resp.status_code == 503

    explicit_empty_app, _explicit_engine = _make_isolated_app(tmp_path, "explicit_empty.sqlite3")
    with TestClient(explicit_empty_app) as explicit_client:
        explicit_client.headers.update(owner_headers(explicit_client, _explicit_engine))
        explicit_resp = explicit_client.get("/api/v1/lots")
        assert explicit_resp.status_code == 200
        assert explicit_resp.json()["data"]["counts"]["all"] == 0


def test_edge_8_alembic_0002_rls_and_checks_offline_sql(tmp_path: Path) -> None:
    """Ca biên 8: Xác nhận migration 0002 bật RLS, đủ CHECK và không có DROP TABLE chiều lên."""
    empty_env = tmp_path / ".env.alembic.lots"
    empty_env.write_bytes(b"")

    env = os.environ.copy()
    env["STARTER_ENV_FILE"] = str(empty_env)
    env["DATABASE_URL"] = ""

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            "backend/alembic.ini",
            "upgrade",
            "head",
            "--sql",
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert proc.returncode == 0, f"alembic upgrade head --sql thất bại:\n{proc.stderr}"
    sql_out = proc.stdout
    sql_upper = sql_out.upper()
    assert "CREATE TABLE PRODUCTS" in sql_upper
    assert "CREATE TABLE LOTS" in sql_upper
    assert "ALTER TABLE PUBLIC.PRODUCTS ENABLE ROW LEVEL SECURITY" in sql_upper
    assert "ALTER TABLE PUBLIC.LOTS ENABLE ROW LEVEL SECURITY" in sql_upper
    assert "expires_at >= received_at" in sql_out.lower()
    assert "quantity >= 0 and quantity <= 100000" in sql_out.lower()
    assert "DROP TABLE" not in sql_upper


def test_create_lot_respects_injected_store_today(tmp_path: Path) -> None:
    """Xác nhận create_lot dùng đúng ngày theo múi giờ truyền vào khi đối chiếu quá khứ."""
    _app, engine = _make_isolated_app(tmp_path, "tz_unit.sqlite3")
    from app.schemas.lot import LotCreate

    with Session(bind=engine) as db:
        created = create_lot(
            db,
            LotCreate(sku="TZ-01", quantity=5, expires_at=date(2026, 12, 5)),
            today=date(2026, 12, 5),
        )
        assert created.received_at == date(2026, 12, 5)
        assert created.days_remaining == 0
        assert created.expiry_status == "urgent"
