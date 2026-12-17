"""Kiểm thử phiên đăng nhập: 3 giờ không thao tác, trần 12 giờ, thu hồi và dọn dẹp."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import UserSession
from app.services import auth_service
from tests.auth_helpers import DEFAULT_PASSWORD, login, make_app, make_user

ME_URL = "/api/v1/auth/me"


class FakeClock:
    """Đồng hồ giả để tua thời gian trong kiểm thử."""

    def __init__(self) -> None:
        self.now = datetime.now(timezone.utc)

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture()
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(auth_service, "utcnow", fake)
    return fake


def test_idle_exactly_three_hours_expires_but_just_under_survives(
    tmp_path: Path, clock: FakeClock
) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "staff@test.vn", "staff")
    with TestClient(app) as client:
        headers = login(client, "staff@test.vn")

        clock.advance(hours=2, minutes=59)
        assert client.get(ME_URL, headers=headers).status_code == 200

        # Thao tác vừa rồi đã kéo dài phiên thêm 3 giờ nữa.
        clock.advance(hours=2, minutes=59)
        assert client.get(ME_URL, headers=headers).status_code == 200

        clock.advance(hours=3)
        resp = client.get(ME_URL, headers=headers)
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."


def test_continuous_activity_hits_twelve_hour_ceiling(tmp_path: Path, clock: FakeClock) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    with TestClient(app) as client:
        headers = login(client, "owner@test.vn")
        for _ in range(11):
            clock.advance(hours=1)
            assert client.get(ME_URL, headers=headers).status_code == 200

        clock.advance(hours=1)
        assert client.get(ME_URL, headers=headers).status_code == 401


def test_last_seen_is_written_at_most_once_per_interval(tmp_path: Path, clock: FakeClock) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")

    def last_seen() -> datetime:
        with Session(bind=engine) as db:
            raw = db.scalars(select(UserSession.last_seen_at)).one()
            return auth_service.as_utc(raw)

    with TestClient(app) as client:
        headers = login(client, "owner@test.vn")
        first = last_seen()

        clock.advance(seconds=30)
        client.get(ME_URL, headers=headers)
        assert last_seen() == first

        clock.advance(seconds=31)
        client.get(ME_URL, headers=headers)
        assert last_seen() > first


def test_locking_account_kills_all_sessions_and_blocks_login(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    staff_id = make_user(engine, "staff@test.vn", "staff")
    with TestClient(app) as client:
        owner = login(client, "owner@test.vn")
        staff_a = login(client, "staff@test.vn")
        staff_b = login(client, "staff@test.vn")

        resp = client.patch(
            f"/api/v1/users/{staff_id}/active", json={"is_active": False}, headers=owner
        )
        assert resp.status_code == 200

        assert client.get(ME_URL, headers=staff_a).status_code == 401
        assert client.get(ME_URL, headers=staff_b).status_code == 401
        assert client.post(
            "/api/v1/auth/login",
            json={"email": "staff@test.vn", "password": DEFAULT_PASSWORD},
        ).status_code == 401

        client.patch(f"/api/v1/users/{staff_id}/active", json={"is_active": True}, headers=owner)
        assert client.get(ME_URL, headers=staff_a).status_code == 401  # phiên cũ không sống lại
        assert login(client, "staff@test.vn")


def test_deactivating_in_db_blocks_token_even_if_session_row_is_fresh(tmp_path: Path) -> None:
    from app.models import User  # noqa: PLC0415

    app, engine = make_app(tmp_path)
    make_user(engine, "staff@test.vn", "staff")
    with TestClient(app) as client:
        headers = login(client, "staff@test.vn")
        with Session(bind=engine) as db:
            user = db.scalar(select(User).where(User.email == "staff@test.vn"))
            user.is_active = False
            db.commit()
        assert client.get(ME_URL, headers=headers).status_code == 401


def test_role_comes_from_database_not_from_token(tmp_path: Path) -> None:
    from app.models import User  # noqa: PLC0415

    app, engine = make_app(tmp_path)
    make_user(engine, "boss@test.vn", "owner")
    with TestClient(app) as client:
        headers = login(client, "boss@test.vn")
        assert client.get("/api/v1/users/staff", headers=headers).status_code == 200

        with Session(bind=engine) as db:
            user = db.scalar(select(User).where(User.email == "boss@test.vn"))
            user.role = "customer"
            db.commit()
        # Token vẫn ghi role=owner nhưng DB đã hạ quyền nên phải bị 403.
        assert client.get("/api/v1/users/staff", headers=headers).status_code == 403


def test_two_devices_are_independent_sessions(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    with TestClient(app) as client:
        a = login(client, "owner@test.vn")
        b = login(client, "owner@test.vn")
        assert a != b
        assert client.get(ME_URL, headers=a).status_code == 200
        assert client.get(ME_URL, headers=b).status_code == 200
    with Session(bind=engine) as db:
        assert len(db.scalars(select(UserSession)).all()) == 2


def test_cleanup_removes_only_long_dead_sessions(tmp_path: Path, clock: FakeClock) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "owner@test.vn", "owner")
    settings = Settings()
    with TestClient(app) as client:
        login(client, "owner@test.vn")  # phiên cũ, sẽ bị bỏ quên
        clock.advance(days=8)
        fresh = login(client, "owner@test.vn")  # phiên mới
        assert fresh

    with Session(bind=engine) as db:
        deleted_sessions, _ = auth_service.cleanup_expired(db, settings, now=clock())
        assert deleted_sessions == 1
        assert len(db.scalars(select(UserSession)).all()) == 1
