"""Tiện ích dùng chung cho kiểm thử: tạo người dùng trực tiếp trong CSDL và đăng nhập lấy token."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app import database
from app.config import Settings
from app.main import create_app
from app.models import Base, User
from app.security import hash_password

DEFAULT_PASSWORD = "MatKhau@2026"


def make_user(
    engine: Engine,
    email: str,
    role: str = "owner",
    password: str = DEFAULT_PASSWORD,
    full_name: str = "Người Dùng Thử",
    is_active: bool = True,
) -> int:
    """Tạo một người dùng và trả về id."""
    with Session(bind=engine) as db:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        db.add(user)
        db.commit()
        return user.id


def login(client: TestClient, email: str, password: str = DEFAULT_PASSWORD) -> dict[str, str]:
    """Đăng nhập qua API và trả về header Authorization."""
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['data']['access_token']}"}


def owner_headers(
    client: TestClient,
    engine: Engine,
    email: str = "owner@test.vn",
) -> dict[str, str]:
    """Tạo chủ cửa hàng mẫu rồi đăng nhập, trả về header Authorization."""
    make_user(engine, email, "owner")
    return login(client, email)


def make_app(tmp_path: Path, db_name: str = "auth_test.sqlite3", **overrides: object) -> tuple[
    FastAPI, Engine
]:
    """Tạo ứng dụng gắn SQLite tạm đã có sẵn bảng, kèm tùy chọn ghi đè cấu hình."""
    db_url = f"sqlite:///{(tmp_path / db_name).as_posix()}"
    engine = database.get_engine(db_url)
    Base.metadata.create_all(bind=engine)
    settings = Settings(DATABASE_URL=db_url, ENVIRONMENT="development", **overrides)
    return create_app(settings), engine
