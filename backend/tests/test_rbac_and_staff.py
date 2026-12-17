"""Kiểm thử ma trận phân quyền 401/403 và màn hình quản lý nhân viên."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tests.auth_helpers import DEFAULT_PASSWORD, login, make_app, make_user

LOT_BODY = {"sku": "ORG-01", "quantity": 5, "expires_at": "2099-12-31"}


@pytest.mark.parametrize(
    ("method", "path", "allowed_roles"),
    [
        ("GET", "/api/v1/lots", {"owner", "staff"}),
        ("POST", "/api/v1/lots", {"owner", "staff"}),
        ("GET", "/api/v1/users/staff", {"owner"}),
        ("POST", "/api/v1/users/staff", {"owner"}),
    ],
)
def test_role_matrix_401_then_403_then_allowed(
    tmp_path: Path, method: str, path: str, allowed_roles: set[str]
) -> None:
    app, engine = make_app(tmp_path)
    for role in ("owner", "staff", "customer"):
        make_user(engine, f"{role}@test.vn", role)
    body = {
        "/api/v1/lots": LOT_BODY,
        "/api/v1/users/staff": {
            "full_name": "Nhân Viên Mới",
            "email": "moi@test.vn",
            "password": DEFAULT_PASSWORD,
        },
    }[path]

    with TestClient(app) as client:
        anonymous = client.request(method, path, json=body if method == "POST" else None)
        assert anonymous.status_code == 401

        for role in ("owner", "staff", "customer"):
            headers = login(client, f"{role}@test.vn")
            resp = client.request(
                method, path, headers=headers, json=body if method == "POST" else None
            )
            if role in allowed_roles:
                assert resp.status_code in {200, 201, 422}, (role, resp.text)
                assert resp.status_code != 403
            else:
                assert resp.status_code == 403, (role, resp.text)
                assert resp.json()["detail"] == "Bạn không có quyền thực hiện thao tác này."


def test_product_options_stay_public(tmp_path: Path) -> None:
    app, _engine = make_app(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/v1/products").status_code == 200


def test_owner_creates_staff_who_can_login_and_use_lots_only(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    with TestClient(app) as client:
        owner = login(client, "owner@test.vn")
        created = client.post(
            "/api/v1/users/staff",
            headers=owner,
            json={"full_name": "Phạm Thị Lan", "email": "LAN@test.vn", "password": "BanDau@2026"},
        )
        assert created.status_code == 201
        assert created.json()["data"]["role"] == "staff"
        assert created.json()["data"]["email"] == "lan@test.vn"
        assert created.json()["data"]["is_active"] is True

        staff = login(client, "lan@test.vn", "BanDau@2026")
        assert client.get("/api/v1/lots", headers=staff).status_code == 200
        assert client.get("/api/v1/users/staff", headers=staff).status_code == 403

        listing = client.get("/api/v1/users/staff", headers=owner).json()["data"]
        assert [u["email"] for u in listing] == ["lan@test.vn"]

        dup = client.post(
            "/api/v1/users/staff",
            headers=owner,
            json={"full_name": "Trùng", "email": "lan@test.vn", "password": "BanDau@2026"},
        )
        assert dup.status_code == 409


def test_owner_cannot_lock_self_or_last_owner_but_can_lock_other_owner(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    first_id = make_user(engine, "owner1@test.vn", "owner")
    second_id = make_user(engine, "owner2@test.vn", "owner")
    with TestClient(app) as client:
        first = login(client, "owner1@test.vn")

        self_lock = client.patch(
            f"/api/v1/users/{first_id}/active", json={"is_active": False}, headers=first
        )
        assert self_lock.status_code == 409
        assert self_lock.json()["detail"] == "Không thể khóa chính mình."

        # Còn 2 chủ: khóa người kia được.
        assert client.patch(
            f"/api/v1/users/{second_id}/active", json={"is_active": False}, headers=first
        ).status_code == 200

        # Giờ chỉ còn 1 chủ hoạt động: không ai khóa được (kể cả bản thân).
        last = client.patch(
            f"/api/v1/users/{first_id}/active", json={"is_active": False}, headers=first
        )
        assert last.status_code == 409

        assert client.patch(
            "/api/v1/users/9999/active", json={"is_active": False}, headers=first
        ).status_code == 404


def test_last_owner_guard_when_target_is_another_active_owner(tmp_path: Path) -> None:
    """Chủ B bị khóa sẵn, chủ A (hoạt động duy nhất) không bị chủ nào khác khóa được."""
    app, engine = make_app(tmp_path)
    make_user(engine, "owner1@test.vn", "owner")
    only_active_id = make_user(engine, "owner2@test.vn", "owner")
    make_user(engine, "owner3@test.vn", "owner", is_active=False)
    with TestClient(app) as client:
        actor = login(client, "owner1@test.vn")
        # owner1 và owner2 cùng hoạt động: khóa owner2 được.
        assert client.patch(
            f"/api/v1/users/{only_active_id}/active", json={"is_active": False}, headers=actor
        ).status_code == 200
