"""Kiểm thử đổi mật khẩu, quên mật khẩu và đặt lại mật khẩu."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.integrations.email_client import EmailSendResult
from app.models import PasswordResetToken
from app.services import auth_service
from tests.auth_helpers import DEFAULT_PASSWORD, login, make_app, make_user

FORGOT_URL = "/api/v1/auth/forgot-password"
RESET_URL = "/api/v1/auth/reset-password"
NEW_PASSWORD = "MoiHoanToan@2027"


@pytest.fixture()
def outbox(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, str]]:
    sent: list[dict[str, str]] = []

    def fake_send(subject: str, html_body: str, to_email: str | None = None, **_: object):
        sent.append({"subject": subject, "html": html_body, "to": to_email or ""})
        return EmailSendResult(sent=True, provider="fake", detail="ok")

    monkeypatch.setattr(auth_service, "send_email_alert", fake_send)
    return sent


def _reset(client: TestClient, token: str, new_password: str = NEW_PASSWORD):
    return client.post(RESET_URL, json={"token": token, "new_password": new_password})


def _token_from(mail: dict[str, str]) -> str:
    match = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", mail["html"])
    assert match is not None
    return match.group(1)


def test_change_password_needs_old_one_and_logs_out_other_devices(tmp_path: Path) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "staff@test.vn", "staff")
    with TestClient(app) as client:
        here = login(client, "staff@test.vn")
        other = login(client, "staff@test.vn")

        wrong = client.post(
            "/api/v1/auth/change-password",
            headers=here,
            json={"current_password": "SaiRoi@12345", "new_password": NEW_PASSWORD},
        )
        # 400, không phải 401: giao diện không được hiểu nhầm là phiên hết hạn.
        assert wrong.status_code == 400
        assert wrong.json()["detail"] == "Mật khẩu hiện tại không đúng."
        assert client.get("/api/v1/auth/me", headers=other).status_code == 200

        ok = client.post(
            "/api/v1/auth/change-password",
            headers=here,
            json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
        )
        assert ok.status_code == 200
        assert client.get("/api/v1/auth/me", headers=here).status_code == 200
        assert client.get("/api/v1/auth/me", headers=other).status_code == 401

        assert client.post(
            "/api/v1/auth/login", json={"email": "staff@test.vn", "password": DEFAULT_PASSWORD}
        ).status_code == 401
        assert login(client, "staff@test.vn", NEW_PASSWORD)


def test_forgot_password_same_answer_for_known_unknown_and_locked(
    tmp_path: Path, outbox: list[dict[str, str]]
) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "customer")
    make_user(engine, "locked@test.vn", "customer", is_active=False)
    with TestClient(app) as client:
        answers = [
            client.post(FORGOT_URL, json={"email": email})
            for email in ("real@test.vn", "nobody@test.vn", "locked@test.vn")
        ]
        assert {r.status_code for r in answers} == {200}
        assert len({r.text for r in answers}) == 1
    assert [m["to"] for m in outbox] == ["real@test.vn"]
    assert "reset-password?token=" in outbox[0]["html"]


def test_forgot_password_throttled_to_one_email_per_minute(
    tmp_path: Path, outbox: list[dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "customer")
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(auth_service, "utcnow", lambda: now)
    with TestClient(app) as client:
        first = client.post(FORGOT_URL, json={"email": "real@test.vn"})
        second = client.post(FORGOT_URL, json={"email": "real@test.vn"})
        assert first.text == second.text and second.status_code == 200
        assert len(outbox) == 1

        monkeypatch.setattr(auth_service, "utcnow", lambda: now + timedelta(seconds=61))
        client.post(FORGOT_URL, json={"email": "real@test.vn"})
        assert len(outbox) == 2

        # Mã cũ bị vô hiệu khi có mã mới.
        old = _reset(client, _token_from(outbox[0]))
        assert old.status_code == 400
        newest = _reset(client, _token_from(outbox[1]))
        assert newest.status_code == 200


def test_reset_password_is_single_use_and_kills_all_sessions(
    tmp_path: Path, outbox: list[dict[str, str]]
) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "staff")
    with TestClient(app) as client:
        old_session = login(client, "real@test.vn")
        client.post(FORGOT_URL, json={"email": "real@test.vn"})
        token = _token_from(outbox[0])

        ok = _reset(client, token)
        assert ok.status_code == 200
        assert client.get("/api/v1/auth/me", headers=old_session).status_code == 401
        assert login(client, "real@test.vn", NEW_PASSWORD)

        again = _reset(client, token, "KhacNua@2028")
        assert again.status_code == 400
        assert again.json()["detail"] == "Đường dẫn đã hết hạn, hãy yêu cầu lại."


def test_reset_password_expires_after_thirty_minutes(
    tmp_path: Path, outbox: list[dict[str, str]], monkeypatch: pytest.MonkeyPatch
) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "staff")
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(auth_service, "utcnow", lambda: now)
    with TestClient(app) as client:
        client.post(FORGOT_URL, json={"email": "real@test.vn"})
        token = _token_from(outbox[0])

        monkeypatch.setattr(auth_service, "utcnow", lambda: now + timedelta(minutes=30, seconds=1))
        expired = _reset(client, token)
        assert expired.status_code == 400

        garbage = _reset(client, "khong-ton-tai")
        assert garbage.status_code == 400


def test_reset_token_is_stored_hashed_only(tmp_path: Path, outbox: list[dict[str, str]]) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "staff")
    with TestClient(app) as client:
        client.post(FORGOT_URL, json={"email": "real@test.vn"})
    raw = _token_from(outbox[0])
    with Session(bind=engine) as db:
        stored = db.scalars(select(PasswordResetToken)).one()
        assert stored.token_hash != raw
        assert raw not in stored.token_hash
        assert len(stored.token_hash) == 64


def test_email_provider_failure_does_not_change_forgot_answer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(*_: object, **__: object) -> EmailSendResult:
        raise RuntimeError("mất kết nối")

    monkeypatch.setattr(auth_service, "send_email_alert", boom)
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "staff")
    with TestClient(app) as client:
        resp = client.post(FORGOT_URL, json={"email": "real@test.vn"})
        assert resp.status_code == 200
        assert "Nếu email tồn tại" in resp.json()["data"]["message"]


def test_reset_rejects_weak_new_password(tmp_path: Path, outbox: list[dict[str, str]]) -> None:
    app, engine = make_app(tmp_path)
    make_user(engine, "real@test.vn", "staff")
    with TestClient(app) as client:
        client.post(FORGOT_URL, json={"email": "real@test.vn"})
        resp = _reset(client, _token_from(outbox[0]), "ngan")
        assert resp.status_code == 422
