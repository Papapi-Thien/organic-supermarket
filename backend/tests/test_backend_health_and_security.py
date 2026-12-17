"""Kiểm thử hộp đen sức khỏe hệ thống, CSDL/RLS, JWT RBAC, APScheduler và HTTP adapters."""

import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
import jwt
import pytest
from fastapi import Depends
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from app import database
from app.config import Settings
from app.database import normalize_database_url
from app.integrations.email_client import send_email_alert
from app.integrations.llm_client import (
    DEFAULT_SUGGESTION_STATUS,
    LlmIntegrationError,
    request_llm_json,
)
from app.main import create_app
from app.models.app_metadata import AppMetadata
from app.scheduler import (
    DAILY_ALERT_JOB_ID,
    create_scheduler,
    shutdown_scheduler,
    start_scheduler,
)
from app.schemas.auth import TokenPrincipal
from app.security import (
    create_access_token,
    hash_password,
    require_role,
    verify_password,
)
from tests.conftest import ORIGINAL_ENV_DATABASE_URL, REPO_ROOT

FORBIDDEN_PROXY_HEADERS: tuple[tuple[str, str], ...] = (
    ("CF-Connecting-IP", "198.51.100.10"),
    ("X-Forwarded-For", "198.51.100.10"),
    ("X-Forwarded-Proto", "https"),
    ("X-Forwarded-Host", "api.example.com"),
    ("X-Real-IP", "198.51.100.10"),
    ("Forwarded", "for=198.51.100.10;proto=https"),
    ("CF-Ray", "89abcdef01234567-SIN"),
    ("True-Client-IP", "198.51.100.10"),
)


def _read_database_url_from_dotenv(dotenv_path: Path) -> str:
    if not dotenv_path.is_file():
        return ""
    for raw_line in dotenv_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[len("export ") :].strip()
        if "=" not in stripped:
            continue
        key, val = stripped.split("=", 1)
        if key.strip() == "DATABASE_URL":
            cleaned = val.strip()
            if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
                cleaned = cleaned[1:-1]
            return cleaned.strip()
    return ""


def _safe_normalize_for_comparison(raw_url: str) -> set[str]:
    trimmed = raw_url.strip()
    if not trimmed:
        return set()
    forms = {trimmed, trimmed.rstrip("/")}
    try:
        norm = normalize_database_url(trimmed)
        forms.add(norm)
        forms.add(norm.rstrip("/"))
    except ValueError:
        pass
    return forms


def test_health_live_and_loopback_guard_readiness(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Kiểm tra /live công khai, /ready loopback IPv4/IPv6 và chặn 8 proxy header trước DB."""
    live_app = create_app(Settings(ENVIRONMENT="development"))
    with TestClient(live_app, client=("203.0.113.25", 50000)) as public_client:
        live_resp = public_client.get("/api/v1/health/live")
        assert live_resp.status_code == 200
        assert live_resp.json() == {
            "success": True,
            "data": {
                "status": "healthy",
                "service": "organic-store-backend",
                "environment": "development",
            },
        }

    dev_no_db_app = create_app(Settings(DATABASE_URL="", ENVIRONMENT="development"))
    for loopback_host in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
        with TestClient(dev_no_db_app, client=(loopback_host, 50000)) as local_client:
            ready_resp = local_client.get("/api/v1/health/ready")
            assert ready_resp.status_code == 200, f"Loopback {loopback_host} phải được phép"
            assert ready_resp.json() == {
                "success": True,
                "data": {
                    "status": "ready",
                    "database": "not_configured",
                },
            }

    sqlite_file = tmp_path / "guard_spy.sqlite3"
    guarded_app = create_app(
        Settings(
            DATABASE_URL=f"sqlite:///{sqlite_file.as_posix()}",
            ENVIRONMENT="development",
        )
    )

    engine_calls = 0
    real_get_engine = database.get_engine

    def spy_get_engine(database_url: str | None = None):
        nonlocal engine_calls
        engine_calls += 1
        return real_get_engine(database_url)

    monkeypatch.setattr(database, "get_engine", spy_get_engine)

    expected_forbidden_body = {
        "success": False,
        "error_code": "FORBIDDEN_LOOPBACK_ONLY",
        "message": "Endpoint này chỉ cho phép kiểm tra nội bộ trên máy chủ.",
    }

    with TestClient(guarded_app, client=("203.0.113.10", 50000)) as ext_client:
        ext_resp = ext_client.get("/api/v1/health/ready")
        assert ext_resp.status_code == 403
        assert ext_resp.json() == expected_forbidden_body
        assert engine_calls == 0

    with TestClient(guarded_app) as default_client:
        default_resp = default_client.get("/api/v1/health/ready")
        assert default_resp.status_code == 403
        assert default_resp.json() == expected_forbidden_body
        assert engine_calls == 0

    with TestClient(guarded_app, client=("127.0.0.1", 50000)) as loopback_client:
        for header_name, header_value in FORBIDDEN_PROXY_HEADERS:
            hdr_resp = loopback_client.get(
                "/api/v1/health/ready",
                headers={header_name: header_value},
            )
            assert hdr_resp.status_code == 403, f"Header {header_name} phải bị chặn 403"
            assert hdr_resp.json() == expected_forbidden_body
            assert engine_calls == 0, (
                f"Không được gọi get_engine khi request mang header {header_name}"
            )


def test_ready_db_cases_and_alembic_offline_database_and_rls(tmp_path: Path) -> None:
    """Kiểm tra Case B/C/D của /ready, normalize_database_url và Alembic --sql offline."""
    sqlite_ok = tmp_path / "ready_connected.sqlite3"
    app_case_c = create_app(Settings(DATABASE_URL=f"sqlite:///{sqlite_ok.as_posix()}"))
    with TestClient(app_case_c, client=("127.0.0.1", 50000)) as client_c:
        resp_c = client_c.get("/api/v1/health/ready")
        assert resp_c.status_code == 200
        assert resp_c.json() == {
            "success": True,
            "data": {"status": "ready", "database": "connected"},
        }

    app_case_b = create_app(
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET="production-safe-jwt-secret-key-over-32-chars",
            CORS_ORIGINS=["https://app.example.com"],
            DATABASE_URL="",
        )
    )
    with TestClient(app_case_b, client=("127.0.0.1", 50000)) as client_b:
        resp_b = client_b.get("/api/v1/health/ready")
        assert resp_b.status_code == 503
        assert resp_b.json() == {
            "success": False,
            "error_code": "DATABASE_UNAVAILABLE",
            "message": "Chưa cấu hình kết nối cơ sở dữ liệu.",
            "data": {"status": "unready", "database": "not_configured"},
        }

    secret_db_password = "TopSecretDbPassword_DoNotLeak_42"
    unreachable_dsn = (
        f"postgresql://organic_user:{secret_db_password}@127.0.0.1:1/organic_db?connect_timeout=1"
    )
    app_case_d = create_app(Settings(DATABASE_URL=unreachable_dsn))
    with TestClient(app_case_d, client=("127.0.0.1", 50000)) as client_d:
        resp_d = client_d.get("/api/v1/health/ready")
        assert resp_d.status_code == 503
        assert resp_d.json() == {
            "success": False,
            "error_code": "DATABASE_UNAVAILABLE",
            "message": "Không thể kết nối cơ sở dữ liệu.",
            "data": {"status": "unready", "database": "unavailable"},
        }
        assert secret_db_password not in resp_d.text
        assert "127.0.0.1:1" not in resp_d.text
        assert "traceback" not in resp_d.text.lower()

    assert (
        normalize_database_url("postgres://u:p@localhost:5432/db?sslmode=require")
        == "postgresql+psycopg://u:p@localhost:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@localhost:5432/db")
        == "postgresql+psycopg://u:p@localhost:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@localhost:5432/db")
        == "postgresql+psycopg://u:p@localhost:5432/db"
    )
    with pytest.raises(ValueError):
        normalize_database_url("postgresql+asyncpg://u:p@localhost:5432/db")
    with pytest.raises(ValueError):
        normalize_database_url("   ")

    empty_env_file = tmp_path / ".env.alembic.empty"
    empty_env_file.write_bytes(b"")

    for dsn_case in ("", "postgresql://user:p%40ss@localhost:5432/postgres"):
        alembic_env = os.environ.copy()
        alembic_env["STARTER_ENV_FILE"] = str(empty_env_file)
        alembic_env["DATABASE_URL"] = dsn_case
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
            env=alembic_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        assert proc.returncode == 0, (
            f"alembic upgrade head --sql thất bại với DATABASE_URL={dsn_case!r}:\n{proc.stderr}"
        )
        sql_out = proc.stdout
        sql_upper = sql_out.upper()
        assert "ENABLE ROW LEVEL SECURITY" in sql_upper
        assert "schema_version >= 1" in sql_out.lower()
        assert "length(trim(key)) > 0" in sql_out.lower()
        assert "DROP TABLE" not in sql_upper


def test_live_postgres_migration_database_and_rls(tmp_path: Path) -> None:
    """Kiểm thử Dual-Mode PostgreSQL thật với chốt chặn an toàn 2 bước P1-4."""
    raw_test_db_url = os.environ.get("TEST_DATABASE_URL", "").strip()
    if not raw_test_db_url:
        pytest.skip(
            "Bỏ qua kiểm thử PostgreSQL trực tiếp ở Buổi 2 do chưa đặt TEST_DATABASE_URL riêng."
        )

    if not raw_test_db_url.startswith("postgresql"):
        pytest.fail(
            "TEST_DATABASE_URL bắt buộc bắt đầu bằng 'postgresql' "
            "(không chấp nhận SQLite hay giao thức khác)."
        )

    try:
        normalized_test_url = normalize_database_url(raw_test_db_url)
    except ValueError as exc:
        pytest.fail(f"TEST_DATABASE_URL không hợp lệ: {exc}")

    dotenv_db_url = _read_database_url_from_dotenv(REPO_ROOT / "backend" / ".env")
    forbidden_urls: set[str] = set()
    for candidate in (
        ORIGINAL_ENV_DATABASE_URL,
        os.environ.get("DATABASE_URL", ""),
        dotenv_db_url,
    ):
        forbidden_urls |= _safe_normalize_for_comparison(candidate)

    test_url_forms = _safe_normalize_for_comparison(raw_test_db_url)
    if test_url_forms & forbidden_urls:
        pytest.fail(
            "Chốt chặn P1-4 Bước 1: TEST_DATABASE_URL trùng với DATABASE_URL hiện có; "
            "dừng ngay trước khi mở kết nối."
        )

    engine = create_engine(normalized_test_url, poolclass=NullPool)
    try:
        with engine.connect() as conn:
            read_only_conn = conn.execution_options(postgresql_readonly=True)
            row = read_only_conn.execute(
                text(
                    "SELECT "
                    "to_regclass('public.alembic_version') IS NOT NULL AS has_alembic, "
                    "to_regclass('public.app_metadata') IS NOT NULL AS has_metadata"
                )
            ).one()
            if bool(row.has_alembic) or bool(row.has_metadata):
                pytest.fail(
                    "Chốt chặn P1-4 Bước 2: CSDL TEST_DATABASE_URL đã có sẵn bảng "
                    "public.alembic_version hoặc public.app_metadata."
                )
            public_tables = (
                read_only_conn.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                )
                .scalars()
                .all()
            )
            if public_tables:
                pytest.fail(
                    "Chốt chặn P1-4 Bước 2: schema public không trống, đã tồn tại bảng: "
                    f"{list(public_tables)}"
                )
    finally:
        engine.dispose()

    empty_env_file = tmp_path / ".env.livepg.empty"
    empty_env_file.write_bytes(b"")
    mig_env = os.environ.copy()
    mig_env["STARTER_ENV_FILE"] = str(empty_env_file)
    mig_env["DATABASE_URL"] = normalized_test_url

    up_proc = subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        cwd=REPO_ROOT,
        env=mig_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    assert up_proc.returncode == 0, f"alembic upgrade head thất bại:\n{up_proc.stderr}"

    verify_engine = create_engine(normalized_test_url, poolclass=NullPool)
    try:
        with verify_engine.connect() as conn:
            rls_flag = conn.execute(
                text(
                    "SELECT c.relrowsecurity "
                    "FROM pg_class c "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public' AND c.relname = 'app_metadata'"
                )
            ).scalar_one()
            assert rls_flag is True, "Bảng public.app_metadata chưa bật Row Level Security"

        with Session(verify_engine) as session:
            session.add(AppMetadata(key="bad_version", value="v", schema_version=0))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()

            session.add(AppMetadata(key="   ", value="v", schema_version=1))
            with pytest.raises(IntegrityError):
                session.commit()
            session.rollback()
    finally:
        verify_engine.dispose()
        down_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "alembic",
                "-c",
                "backend/alembic.ini",
                "downgrade",
                "base",
            ],
            cwd=REPO_ROOT,
            env=mig_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        assert down_proc.returncode == 0, (
            f"alembic downgrade base thất bại:\n{down_proc.stderr}"
        )


def test_jwt_rbac_password_and_settings_rbac_and_guardrails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Kiểm tra phân quyền JWT require_role, giới hạn bcrypt 72 byte và chốt chặn Settings."""
    settings = Settings(
        JWT_SECRET="unit-test-jwt-secret-key-at-least-32-bytes",
        JWT_ALGORITHM="HS256",
    )
    rbac_app = create_app(settings)

    @rbac_app.get("/api/v1/_probe-owner")
    def probe_owner_endpoint(
        principal: TokenPrincipal = Depends(require_role("owner")),
    ) -> dict[str, str]:
        return {"sub": principal.sub, "role": principal.role}

    with TestClient(rbac_app) as client:
        no_token_resp = client.get("/api/v1/_probe-owner")
        assert no_token_resp.status_code == 401
        assert "Bearer" in no_token_resp.headers.get("WWW-Authenticate", "")

        token_no_exp = jwt.encode(
            {"sub": "owner-1", "role": "owner"},
            settings.JWT_SECRET,
            algorithm=settings.JWT_ALGORITHM,
        )
        no_exp_resp = client.get(
            "/api/v1/_probe-owner",
            headers={"Authorization": f"Bearer {token_no_exp}"},
        )
        assert no_exp_resp.status_code == 401
        assert "Bearer" in no_exp_resp.headers.get("WWW-Authenticate", "")
        assert no_exp_resp.json()["detail"] == "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."

        expired_token = create_access_token(
            "owner-1",
            "owner",
            expires_minutes=-5,
            settings=settings,
        )
        expired_resp = client.get(
            "/api/v1/_probe-owner",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert expired_resp.status_code == 401
        assert "Bearer" in expired_resp.headers.get("WWW-Authenticate", "")
        assert expired_resp.json()["detail"] == "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."

        bad_sig_token = jwt.encode(
            {
                "sub": "owner-1",
                "role": "owner",
                "exp": int((datetime.now(timezone.utc) + timedelta(minutes=15)).timestamp()),
            },
            "wrong-signing-secret-key-at-least-32-bytes",
            algorithm="HS256",
        )
        bad_sig_resp = client.get(
            "/api/v1/_probe-owner",
            headers={"Authorization": f"Bearer {bad_sig_token}"},
        )
        assert bad_sig_resp.status_code == 401
        assert bad_sig_resp.json()["detail"] == "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."

        for forbidden_role in ("staff", "customer"):
            low_priv_token = create_access_token(
                f"user-{forbidden_role}",
                forbidden_role,
                settings=settings,
            )
            forbidden_resp = client.get(
                "/api/v1/_probe-owner",
                headers={"Authorization": f"Bearer {low_priv_token}"},
            )
            assert forbidden_resp.status_code == 403
            assert (
                forbidden_resp.json()["detail"] == "Bạn không có quyền thực hiện thao tác này."
            )

        owner_token = create_access_token("owner-main", "owner", settings=settings)
        owner_resp = client.get(
            "/api/v1/_probe-owner",
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        assert owner_resp.status_code == 200
        assert owner_resp.json() == {"sub": "owner-main", "role": "owner"}

    valid_hash = hash_password("MatKhauCuaHang2026!")
    assert verify_password("MatKhauCuaHang2026!", valid_hash) is True
    assert verify_password("MatKhauSai!", valid_hash) is False

    over_72_ascii = "x" * 73
    over_72_utf8_vn = "ă" * 40
    with pytest.raises(ValueError):
        hash_password(over_72_ascii)
    with pytest.raises(ValueError):
        hash_password(over_72_utf8_vn)

    assert verify_password(over_72_ascii, valid_hash) is False
    assert verify_password(over_72_utf8_vn, valid_hash) is False
    assert verify_password("MatKhauCuaHang2026!", "invalid-bcrypt-format") is False

    default_settings = Settings()
    assert len(Settings.model_fields) == 29
    assert default_settings.APP_NAME == "organic-store-backend"
    assert default_settings.ENVIRONMENT == "development"
    assert default_settings.APP_TIMEZONE == "Asia/Ho_Chi_Minh"
    assert default_settings.SCHEDULER_ENABLED is False

    custom_env_file = tmp_path / ".env.with_extra"
    custom_env_file.write_text(
        "UNEXPECTED_EXTRA_VARIABLE=ignored_value\nAPP_NAME=custom-organic-backend\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("STARTER_ENV_FILE", str(custom_env_file))
    extra_settings = Settings()
    assert extra_settings.APP_NAME == "custom-organic-backend"

    fake_db_secret = "postgresql://u:FAKE_DB_SECRET_9001@localhost:5432/db"
    fake_jwt_secret = "FAKE_JWT_SECRET_VALUE_AT_LEAST_32_CHARS_9002"
    fake_email_secret = "FAKE_EMAIL_API_KEY_SECRET_9003"
    fake_ai_secret = "FAKE_AI_API_KEY_SECRET_9004"

    valid_prod_settings = Settings(
        ENVIRONMENT="production",
        CORS_ORIGINS=["https://shop.example.com"],
        DATABASE_URL=fake_db_secret,
        JWT_SECRET=fake_jwt_secret,
        EMAIL_API_KEY=fake_email_secret,
        AI_API_KEY=fake_ai_secret,
    )
    valid_repr = repr(valid_prod_settings)
    for secret_value in (
        "FAKE_DB_SECRET_9001",
        fake_db_secret,
        fake_jwt_secret,
        fake_email_secret,
        fake_ai_secret,
    ):
        assert secret_value not in valid_repr

    with pytest.raises(ValidationError) as prod_cors_exc:
        Settings(
            ENVIRONMENT="production",
            CORS_ORIGINS=["*"],
            DATABASE_URL=fake_db_secret,
            JWT_SECRET=fake_jwt_secret,
            EMAIL_API_KEY=fake_email_secret,
            AI_API_KEY=fake_ai_secret,
        )
    prod_err_str = str(prod_cors_exc.value)
    for secret_value in (
        "FAKE_DB_SECRET_9001",
        fake_db_secret,
        fake_jwt_secret,
        fake_email_secret,
        fake_ai_secret,
    ):
        assert secret_value not in prod_err_str

    with pytest.raises((ValidationError, ValueError)):
        Settings(
            ENVIRONMENT="production",
            CORS_ORIGINS=["https://shop.example.com"],
            JWT_SECRET="dev-only-change-me-at-least-32-chars-secret",
        )

    with pytest.raises((ValidationError, ValueError)):
        Settings(APP_TIMEZONE="Invalid/Zone")

    assert DEFAULT_SUGGESTION_STATUS == "Chờ duyệt"


class _SampleDiscountOutput(BaseModel):
    sku: str
    discount_percent: int = Field(ge=5, le=50)
    reason: str


def test_apscheduler_email_and_llm_adapters_scheduler_and_integrations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Kiểm tra APScheduler 07:00 Asia/Ho_Chi_Minh và MockTransport cho Email/LLM."""
    monkeypatch.setenv("TZ", "UTC")
    assert DAILY_ALERT_JOB_ID == "daily_expiry_alert"

    sched = create_scheduler(Settings())
    assert sched.running is False
    sched_tz_name = getattr(sched.timezone, "key", str(sched.timezone))
    assert sched_tz_name == "Asia/Ho_Chi_Minh"

    job = sched.get_job(DAILY_ALERT_JOB_ID)
    assert job is not None
    job_tz_name = getattr(job.trigger.timezone, "key", str(job.trigger.timezone))
    assert job_tz_name == "Asia/Ho_Chi_Minh"

    hcm_tz = ZoneInfo("Asia/Ho_Chi_Minh")
    ref_midnight = datetime(2030, 6, 15, 0, 0, tzinfo=hcm_tz)
    next_fire = job.trigger.get_next_fire_time(None, ref_midnight)
    assert next_fire == datetime(2030, 6, 15, 7, 0, tzinfo=hcm_tz)

    assert start_scheduler(Settings(SCHEDULER_ENABLED=False)) is None
    shutdown_scheduler(None)

    email_secret = "SECRET-EMAIL-API-KEY-NEVER-EXPOSE-777"
    seen_requests: list[httpx.Request] = []

    def unexpected_handler(request: httpx.Request) -> httpx.Response:
        seen_requests.append(request)
        return httpx.Response(200, json={"ok": True})

    none_res = send_email_alert(
        subject="Cảnh báo lô cận hạn",
        html_body="<p>Danh sách lô hàng</p>",
        to_email="owner@example.com",
        settings=Settings(
            EMAIL_PROVIDER="none",
            EMAIL_API_KEY=email_secret,
            EMAIL_FROM="noreply@example.com",
            EMAIL_ALERT_TO="owner@example.com",
        ),
        transport=httpx.MockTransport(unexpected_handler),
    )
    assert none_res.sent is False
    assert len(seen_requests) == 0

    for provider_name, api_url in (
        ("brevo", "https://api.brevo.com/v3/smtp/email"),
        ("resend", "https://api.resend.com/emails"),
    ):
        ok_calls = 0

        def ok_handler(request: httpx.Request) -> httpx.Response:
            nonlocal ok_calls
            ok_calls += 1
            return httpx.Response(200, json={"id": "msg-1"})

        provider_settings = Settings(
            EMAIL_PROVIDER=provider_name,
            EMAIL_API_URL=api_url,
            EMAIL_API_KEY=email_secret,
            EMAIL_FROM="noreply@example.com",
            EMAIL_ALERT_TO="owner@example.com",
        )
        res_200 = send_email_alert(
            subject="Cảnh báo 07:00",
            html_body="<p>3 lô cận hạn</p>",
            settings=provider_settings,
            transport=httpx.MockTransport(ok_handler),
        )
        assert res_200.sent is True
        assert res_200.detail == "sent"
        assert ok_calls == 1

        redirect_calls = 0

        def redirect_302_handler(request: httpx.Request) -> httpx.Response:
            nonlocal redirect_calls
            redirect_calls += 1
            return httpx.Response(302, headers={"Location": "https://example.com/hook"})

        res_302 = send_email_alert(
            subject="Cảnh báo 07:00",
            html_body="<p>3 lô cận hạn</p>",
            settings=provider_settings,
            transport=httpx.MockTransport(redirect_302_handler),
        )
        assert res_302.sent is False
        assert redirect_calls == 1

    gas_settings = Settings(
        EMAIL_PROVIDER="apps_script",
        EMAIL_API_URL="https://script.google.com/macros/s/deployment/exec",
        EMAIL_API_KEY=email_secret,
        EMAIL_FROM="noreply@example.com",
        EMAIL_ALERT_TO="owner@example.com",
    )
    gas_requests: list[httpx.Request] = []

    def gas_redirect_ok_handler(request: httpx.Request) -> httpx.Response:
        gas_requests.append(request)
        if len(gas_requests) == 1:
            assert request.method == "POST"
            return httpx.Response(
                302,
                headers={"Location": "https://script.googleusercontent.com/macros/echo?k=1"},
            )
        assert request.method == "GET"
        assert request.content == b""
        assert email_secret not in str(request.url)
        for hdr_val in request.headers.values():
            assert email_secret not in hdr_val
        return httpx.Response(200, json={"ok": True})

    gas_ok = send_email_alert(
        subject="Cảnh báo GAS",
        html_body="<p>Nội dung</p>",
        settings=gas_settings,
        transport=httpx.MockTransport(gas_redirect_ok_handler),
    )
    assert gas_ok.sent is True
    assert len(gas_requests) == 2

    for bad_status, bad_location in (
        (307, "https://evil.example/steal"),
        (302, "https://evil.example/echo"),
        (302, "http://script.googleusercontent.com/echo"),
    ):
        bad_hops = 0

        def bad_redirect_handler(request: httpx.Request) -> httpx.Response:
            nonlocal bad_hops
            bad_hops += 1
            if bad_hops == 1:
                return httpx.Response(bad_status, headers={"Location": bad_location})
            return httpx.Response(200, json={"ok": True})

        bad_redirect_res = send_email_alert(
            subject="Cảnh báo GAS chặn redirect lạ",
            html_body="<p>Nội dung</p>",
            settings=gas_settings,
            transport=httpx.MockTransport(bad_redirect_handler),
        )
        assert bad_redirect_res.sent is False
        assert bad_hops == 1
        assert email_secret not in bad_redirect_res.detail

    gas_false = send_email_alert(
        subject="Cảnh báo GAS lỗi",
        html_body="<p>Nội dung</p>",
        settings=gas_settings,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(200, json={"ok": False, "error": "quota"})
        ),
    )
    assert gas_false.sent is False

    def email_timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(f"Timeout carrying {email_secret}", request=request)

    timeout_res = send_email_alert(
        subject="Cảnh báo timeout",
        html_body="<p>Nội dung</p>",
        settings=Settings(
            EMAIL_PROVIDER="brevo",
            EMAIL_API_URL="https://api.brevo.com/v3/smtp/email",
            EMAIL_API_KEY=email_secret,
            EMAIL_FROM="noreply@example.com",
            EMAIL_ALERT_TO="owner@example.com",
        ),
        transport=httpx.MockTransport(email_timeout_handler),
    )
    assert timeout_res.sent is False
    assert email_secret not in timeout_res.detail

    err500_res = send_email_alert(
        subject="Cảnh báo 500",
        html_body="<p>Nội dung</p>",
        settings=Settings(
            EMAIL_PROVIDER="resend",
            EMAIL_API_URL="https://api.resend.com/emails",
            EMAIL_API_KEY=email_secret,
            EMAIL_FROM="noreply@example.com",
            EMAIL_ALERT_TO="owner@example.com",
        ),
        transport=httpx.MockTransport(
            lambda req: httpx.Response(500, text=f"Server error {email_secret}")
        ),
    )
    assert err500_res.sent is False
    assert email_secret not in err500_res.detail

    ai_secret = "SECRET-AI-OPENROUTER-KEY-NEVER-EXPOSE-555"
    llm_http_calls = 0

    def llm_unused_handler(request: httpx.Request) -> httpx.Response:
        nonlocal llm_http_calls
        llm_http_calls += 1
        return httpx.Response(200, json={})

    with pytest.raises(LlmIntegrationError):
        request_llm_json(
            system_prompt="Bạn là trợ lý cửa hàng.",
            user_prompt="Đề xuất giảm giá.",
            schema_cls=_SampleDiscountOutput,
            settings=Settings(AI_API_KEY=""),
            transport=httpx.MockTransport(llm_unused_handler),
        )
    assert llm_http_calls == 0

    ai_settings = Settings(
        AI_BASE_URL="https://openrouter.ai/api/v1",
        AI_API_KEY=ai_secret,
        AI_MODEL="google/gemini-2.5-flash",
    )
    valid_llm = request_llm_json(
        system_prompt="Trả JSON hợp lệ.",
        user_prompt="Phân tích lô rau cải.",
        schema_cls=_SampleDiscountOutput,
        settings=ai_settings,
        transport=httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"sku": "RAU-001", "discount_percent": 25, '
                                    '"reason": "Còn 2 ngày sử dụng"}'
                                )
                            }
                        }
                    ]
                },
            )
        ),
    )
    assert isinstance(valid_llm, _SampleDiscountOutput)
    assert valid_llm.sku == "RAU-001"
    assert valid_llm.discount_percent == 25

    with pytest.raises(LlmIntegrationError) as exc_500:
        request_llm_json(
            system_prompt="sys",
            user_prompt="usr",
            schema_cls=_SampleDiscountOutput,
            settings=ai_settings,
            transport=httpx.MockTransport(
                lambda req: httpx.Response(500, text=f"Upstream failure {ai_secret}")
            ),
        )
    assert ai_secret not in str(exc_500.value)

    def llm_timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout(f"Connect timeout {ai_secret}", request=request)

    with pytest.raises(LlmIntegrationError) as exc_timeout:
        request_llm_json(
            system_prompt="sys",
            user_prompt="usr",
            schema_cls=_SampleDiscountOutput,
            settings=ai_settings,
            transport=httpx.MockTransport(llm_timeout_handler),
        )
    assert ai_secret not in str(exc_timeout.value)

    with pytest.raises(LlmIntegrationError) as exc_schema:
        request_llm_json(
            system_prompt="sys",
            user_prompt="usr",
            schema_cls=_SampleDiscountOutput,
            settings=ai_settings,
            transport=httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    json={
                        "choices": [
                            {
                                "message": {
                                    "content": (
                                        '{"sku": "RAU-001", "discount_percent": 95, '
                                        '"reason": "Vượt trần"}'
                                    )
                                }
                            }
                        ]
                    },
                )
            ),
        )
    assert ai_secret not in str(exc_schema.value)
