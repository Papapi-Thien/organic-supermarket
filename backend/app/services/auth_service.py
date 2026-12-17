"""Nghiệp vụ đăng nhập, phiên làm việc, đăng ký và mật khẩu (đổi, quên, đặt lại)."""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from fastapi import HTTPException
from sqlalchemy import delete, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.integrations.email_client import send_email_alert
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_session import UserSession
from app.security import BEARER_AUTH_HEADERS, create_access_token, hash_password, verify_password

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS_MESSAGE = "Email hoặc mật khẩu không đúng."
INVALID_SESSION_MESSAGE = "Phiên đăng nhập không hợp lệ hoặc đã hết hạn."
RESET_LINK_INVALID_MESSAGE = "Đường dẫn đã hết hạn, hãy yêu cầu lại."
FORGOT_PASSWORD_MESSAGE = (
    "Nếu email tồn tại, chúng tôi đã gửi hướng dẫn đặt lại mật khẩu. "
    "Đường dẫn có hiệu lực trong 30 phút."
)
CLEANUP_GRACE_DAYS = 7


def utcnow() -> datetime:
    """Trả về thời điểm hiện tại theo UTC (tách riêng để kiểm thử có thể giả lập đồng hồ)."""
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    """Chuẩn hóa datetime đọc từ CSDL (SQLite trả về dạng không múi giờ) sang UTC có múi giờ."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


@dataclass(frozen=True)
class PendingEmail:
    """Email cần gửi sau khi đã trả phản hồi cho người dùng."""

    to_email: str
    subject: str
    html_body: str


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    """Băm giả để thời gian xử lý khi email không tồn tại gần bằng khi email có tồn tại."""
    return hash_password("dummy-password-for-timing-only")


def _invalid_session() -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=INVALID_SESSION_MESSAGE,
        headers=BEARER_AUTH_HEADERS,
    )


def hash_reset_token(raw_token: str) -> str:
    """Băm SHA-256 mã đặt lại mật khẩu; hệ thống không lưu mã gốc."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def get_user_by_email(db: Session, email: str) -> User | None:
    """Tìm người dùng theo email đã chuẩn hóa chữ thường."""
    return db.scalar(select(User).where(User.email == email))


def revoke_user_sessions(
    db: Session,
    user_id: int,
    now: datetime,
    except_session_id: uuid.UUID | None = None,
) -> None:
    """Thu hồi mọi phiên còn hiệu lực của một người dùng (có thể giữ lại một phiên)."""
    stmt = (
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if except_session_id is not None:
        stmt = stmt.where(UserSession.id != except_session_id)
    db.execute(stmt)


def login(
    db: Session,
    settings: Settings,
    email: str,
    password: str,
    user_agent: str | None = None,
) -> tuple[str, datetime, User]:
    """Đăng nhập: kiểm tra mật khẩu, tạo phiên mới và cấp JWT mang mã phiên."""
    user = get_user_by_email(db, email)
    stored_hash = user.password_hash if user is not None else _dummy_password_hash()
    password_ok = verify_password(password, stored_hash)
    if user is None or not password_ok or not user.is_active:
        raise HTTPException(status_code=401, detail=INVALID_CREDENTIALS_MESSAGE)

    now = utcnow()
    session = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        created_at=now,
        last_seen_at=now,
        user_agent=(user_agent or "")[:255] or None,
    )
    db.add(session)
    db.flush()
    absolute = timedelta(hours=settings.SESSION_ABSOLUTE_HOURS)
    token = create_access_token(
        str(user.id),
        user.role,  # type: ignore[arg-type]
        expires_minutes=int(absolute.total_seconds() // 60),
        settings=settings,
        sid=str(session.id),
    )
    db.commit()
    return token, now + absolute, user


def validate_session(
    db: Session,
    settings: Settings,
    sid: str | None,
    subject: str,
) -> tuple[User, UserSession]:
    """Kiểm tra phiên và tài khoản ở mỗi yêu cầu; cập nhật mốc thao tác gần nhất."""
    if not sid:
        raise _invalid_session()
    try:
        session_id = uuid.UUID(sid)
        user_id = int(subject)
    except ValueError as exc:
        raise _invalid_session() from exc

    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.id == session_id)
    ).first()
    if row is None:
        raise _invalid_session()
    session, user = row
    if session.user_id != user_id or session.revoked_at is not None or not user.is_active:
        raise _invalid_session()

    now = utcnow()
    last_seen = as_utc(session.last_seen_at)
    created = as_utc(session.created_at)
    if now - last_seen >= timedelta(minutes=settings.SESSION_IDLE_MINUTES):
        raise _invalid_session()
    if now - created >= timedelta(hours=settings.SESSION_ABSOLUTE_HOURS):
        raise _invalid_session()

    if now - last_seen >= timedelta(seconds=settings.SESSION_TOUCH_INTERVAL_SECONDS):
        session.last_seen_at = now
        db.commit()
    return user, session


def logout(db: Session, session_id: uuid.UUID) -> None:
    """Thu hồi phiên hiện tại."""
    now = utcnow()
    db.execute(
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()


def register_customer(db: Session, full_name: str, email: str, password: str) -> User:
    """Khách tự đăng ký; vai trò luôn là `customer`."""
    if get_user_by_email(db, email) is not None:
        raise HTTPException(
            status_code=409,
            detail="Email này đã được đăng ký. Hãy đăng nhập hoặc dùng email khác.",
        )
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role="customer",
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email này đã được đăng ký. Hãy đăng nhập hoặc dùng email khác.",
        ) from exc
    db.refresh(user)
    return user


def change_password(
    db: Session,
    user: User,
    current_session_id: uuid.UUID,
    current_password: str,
    new_password: str,
) -> None:
    """Đổi mật khẩu khi đang đăng nhập; các phiên khác của người này bị đăng xuất."""
    if not verify_password(current_password, user.password_hash):
        # Dùng 400 (không dùng 401) để giao diện không tưởng là phiên đã hết hạn.
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng.")
    user.password_hash = hash_password(new_password)
    revoke_user_sessions(db, user.id, utcnow(), except_session_id=current_session_id)
    db.commit()


def request_password_reset(
    db: Session,
    settings: Settings,
    email: str,
) -> PendingEmail | None:
    """Tạo mã đặt lại mật khẩu cho tài khoản đang hoạt động; trả về email cần gửi (nếu có)."""
    user = get_user_by_email(db, email)
    if user is None or not user.is_active:
        return None

    now = utcnow()
    latest_created = db.scalar(
        select(PasswordResetToken.created_at)
        .where(PasswordResetToken.user_id == user.id)
        .order_by(PasswordResetToken.created_at.desc())
        .limit(1)
    )
    if latest_created is not None and now - as_utc(latest_created) < timedelta(
        seconds=settings.PASSWORD_RESET_MIN_INTERVAL_SECONDS
    ):
        return None

    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
            created_at=now,
        )
    )
    db.commit()

    base_url = settings.FRONTEND_BASE_URL.strip().rstrip("/")
    link = f"{base_url}/reset-password?token={raw_token}"
    html_body = (
        f"<p>Xin chào {_escape_html(user.full_name)},</p>"
        "<p>Bạn vừa yêu cầu đặt lại mật khẩu tại AUAU Food. "
        f"Đường dẫn dưới đây có hiệu lực trong {settings.PASSWORD_RESET_EXPIRE_MINUTES} phút "
        "và chỉ dùng được một lần:</p>"
        f'<p><a href="{link}">{link}</a></p>'
        "<p>Nếu không phải bạn yêu cầu, hãy bỏ qua email này.</p>"
    )
    return PendingEmail(
        to_email=user.email,
        subject="Đặt lại mật khẩu AUAU Food",
        html_body=html_body,
    )


def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def deliver_reset_email(pending: PendingEmail, settings: Settings) -> None:
    """Gửi email đặt lại mật khẩu; mọi lỗi chỉ ghi log, không làm đổi phản hồi cho người dùng."""
    try:
        result = send_email_alert(
            subject=pending.subject,
            html_body=pending.html_body,
            to_email=pending.to_email,
            settings=settings,
        )
    except Exception:  # noqa: BLE001 - không để lỗi gửi mail lộ ra ngoài
        logger.exception("Không gửi được email đặt lại mật khẩu.")
        return
    if not result.sent:
        logger.warning("Email đặt lại mật khẩu chưa được gửi: %s", result.detail)
        if settings.ENVIRONMENT.strip().lower() == "development":
            logger.warning("Nội dung email (chỉ hiện ở development): %s", pending.html_body)


def reset_password(db: Session, token: str, new_password: str) -> None:
    """Đặt lại mật khẩu bằng mã còn hạn và chưa dùng; thu hồi mọi phiên của người này."""
    now = utcnow()
    record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == hash_reset_token(token))
    )
    if (
        record is None
        or record.used_at is not None
        or as_utc(record.expires_at) <= now
    ):
        raise HTTPException(status_code=400, detail=RESET_LINK_INVALID_MESSAGE)
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail=RESET_LINK_INVALID_MESSAGE)

    user.password_hash = hash_password(new_password)
    db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    revoke_user_sessions(db, user.id, now)
    db.commit()


def cleanup_expired(
    db: Session,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[int, int]:
    """Xóa phiên và mã đặt lại đã hết hạn hoặc bị thu hồi quá 7 ngày. Trả về (phiên, mã)."""
    current = now or utcnow()
    grace = timedelta(days=CLEANUP_GRACE_DAYS)
    idle_cutoff = current - timedelta(minutes=settings.SESSION_IDLE_MINUTES) - grace
    absolute_cutoff = current - timedelta(hours=settings.SESSION_ABSOLUTE_HOURS) - grace
    sessions_deleted = db.execute(
        delete(UserSession).where(
            or_(
                UserSession.revoked_at < current - grace,
                UserSession.last_seen_at < idle_cutoff,
                UserSession.created_at < absolute_cutoff,
            )
        )
    ).rowcount
    tokens_deleted = db.execute(
        delete(PasswordResetToken).where(
            or_(
                PasswordResetToken.expires_at < current - grace,
                PasswordResetToken.used_at < current - grace,
            )
        )
    ).rowcount
    db.commit()
    return int(sessions_deleted or 0), int(tokens_deleted or 0)
