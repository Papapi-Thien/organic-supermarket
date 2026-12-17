"""Kiểm thử đăng nhập, đăng xuất, thông tin cá nhân và đăng ký (Vùng Rủi Ro Cao: JWT)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import User, UserSession
from app.security import create_access_token
from tests.auth_helpers import DEFAULT_PASSWORD, login, make_app, make_user

LOGIN_URL = "/api/v1/auth/login"
GENERIC_LOGIN_ERROR = "Email hoặc mật khẩu không đúng."


def test_login_success_returns_token_user_and_creates_session(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner", full_name="Chủ Thử")
    with TestClient(app) as client:
        resp = client.post(
            LOGIN_URL,
            json={"email": " Owner@Test.vn ", "password": DEFAULT_PASSWORD},
        )
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == "owner@test.vn"
        assert data["user"]["role"] == "owner"
        assert "password" not in str(data).lower()

        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {data['access_token']}"},
        )
        assert me.status_code == 200
        assert me.json()["data"]["full_name"] == "Chủ Thử"

    with Session(bind=engine) as db:
        assert len(db.scalars(select(UserSession)).all()) == 1


def test_login_failures_share_one_message_and_status(tmp_path: Path) -> None:
    """Sai email, sai mật khẩu, tài khoản khóa, mật khẩu quá 72 byte: cùng một câu trả lời."""
    app, engine = make_app(tmp_path)
    make_user(engine, "ok@test.vn", "staff")
    make_user(engine, "locked@test.vn", "staff", is_active=False)
    with TestClient(app) as client:
        attempts = [
            {"email": "missing@test.vn", "password": DEFAULT_PASSWORD},
            {"email": "ok@test.vn", "password": "SaiMatKhau!!"},
            {"email": "locked@test.vn", "password": DEFAULT_PASSWORD},
            {"email": "ok@test.vn", "password": "x" * 80},
        ]
        for body in attempts:
            resp = client.post(LOGIN_URL, json=body)
            assert resp.status_code == 401, body
            assert resp.json()["detail"] == GENERIC_LOGIN_ERROR

    with Session(bind=engine) as db:
        assert db.scalars(select(UserSession)).first() is None


def test_endpoints_reject_missing_garbage_and_sessionless_tokens(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    with TestClient(app) as client:
        assert client.get("/api/v1/auth/me").status_code == 401
        bad = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
        assert bad.status_code == 401

        no_sid = create_access_token("1", "owner", settings=Settings())
        sessionless = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {no_sid}"})
        assert sessionless.status_code == 401


def test_logout_revokes_current_session_only(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    with TestClient(app) as client:
        device_a = login(client, "owner@test.vn")
        device_b = login(client, "owner@test.vn")

        assert client.post("/api/v1/auth/logout", headers=device_a).status_code == 200
        assert client.get("/api/v1/auth/me", headers=device_a).status_code == 401
        assert client.get("/api/v1/auth/me", headers=device_b).status_code == 200


def test_register_always_creates_customer_and_blocks_duplicate_email(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": "  Lê   Minh Anh ",
                "email": "Khach@Mail.com",
                "password": "MatKhau@2026",
                "role": "owner",
            },
        )
        assert resp.status_code == 201
        assert resp.json()["data"]["role"] == "customer"
        assert resp.json()["data"]["full_name"] == "Lê Minh Anh"

        dup = client.post(
            "/api/v1/auth/register",
            json={"full_name": "Khác", "email": "khach@mail.com", "password": "MatKhau@2026"},
        )
        assert dup.status_code == 409

        assert login(client, "khach@mail.com")

    with Session(bind=engine) as db:
        user = db.scalar(select(User).where(User.email == "khach@mail.com"))
        assert user is not None and user.role == "customer"
        assert user.password_hash != "MatKhau@2026"


def test_register_validation_messages_are_vietnamese(tmp_path: Path) -> None:
    app, _engine = make_app(tmp_path)
    with TestClient(app) as client:
        short = client.post(
            "/api/v1/auth/register",
            json={"full_name": "A", "email": "a@b.vn", "password": "abc123"},
        )
        assert short.status_code == 422
        assert "tối thiểu 8 ký tự" in short.json()["detail"][0]["msg"]

        too_long = client.post(
            "/api/v1/auth/register",
            json={"full_name": "A", "email": "a@b.vn", "password": "ă" * 40},
        )
        assert too_long.status_code == 422
        assert "72 byte" in too_long.json()["detail"][0]["msg"]

        bad_email = client.post(
            "/api/v1/auth/register",
            json={"full_name": "A", "email": "khong-phai-email", "password": "MatKhau@2026"},
        )
        assert bad_email.status_code == 422
        assert bad_email.json()["detail"][0]["msg"] == "Email không hợp lệ."
