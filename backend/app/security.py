"""Tiện ích băm mật khẩu bcrypt, tạo và xác thực JWT cùng phân quyền vai trò."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import ValidationError

from app.config import Settings, get_settings
from app.schemas.auth import RoleLiteral, TokenPrincipal

MAX_BCRYPT_PASSWORD_BYTES = 72
BEARER_AUTH_HEADERS = {"WWW-Authenticate": "Bearer"}

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(plain: str) -> str:
    """Băm mật khẩu bằng bcrypt và chặn mật khẩu vượt quá giới hạn 72 byte UTF-8."""
    raw_bytes = plain.encode("utf-8")
    if len(raw_bytes) > MAX_BCRYPT_PASSWORD_BYTES:
        raise ValueError(
            "Mật khẩu không được vượt quá 72 byte theo chuẩn mã hóa UTF-8 của bcrypt."
        )
    hashed = bcrypt.hashpw(raw_bytes, bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain: str, hashed: str) -> bool:
    """Đối chiếu mật khẩu với chuỗi băm bcrypt an toàn, không gây lỗi 500."""
    if not isinstance(plain, str) or not isinstance(hashed, str) or not hashed:
        return False
    plain_bytes = plain.encode("utf-8")
    if len(plain_bytes) > MAX_BCRYPT_PASSWORD_BYTES:
        return False
    try:
        return bcrypt.checkpw(plain_bytes, hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(
    subject: str,
    role: RoleLiteral,
    expires_minutes: int | None = None,
    settings: Settings | None = None,
    sid: str | None = None,
) -> str:
    """Tạo JWT chứa định danh người dùng, mã phiên, vai trò và thời điểm hết hạn tối đa."""
    s = settings if settings is not None else get_settings()
    if expires_minutes is None:
        expires_minutes = s.SESSION_ABSOLUTE_HOURS * 60
    expire_at = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload: dict[str, object] = {
        "sub": subject,
        "role": role,
        "exp": int(expire_at.timestamp()),
    }
    if sid is not None:
        payload["sid"] = sid
    return jwt.encode(payload, s.JWT_SECRET, algorithm=s.JWT_ALGORITHM)


def decode_access_token(
    token: str,
    settings: Settings | None = None,
) -> TokenPrincipal:
    """Giải mã và xác thực JWT, trả về TokenPrincipal hoặc ném lỗi 401."""
    s = settings if settings is not None else get_settings()
    try:
        payload = jwt.decode(
            token,
            s.JWT_SECRET,
            algorithms=[s.JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=401,
            detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
            headers=BEARER_AUTH_HEADERS,
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=401,
            detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
            headers=BEARER_AUTH_HEADERS,
        ) from exc

    try:
        return TokenPrincipal.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=401,
            detail="Phiên đăng nhập không hợp lệ hoặc đã hết hạn.",
            headers=BEARER_AUTH_HEADERS,
        ) from exc


def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> TokenPrincipal:
    """Trích xuất người dùng hiện tại từ header Authorization dạng Bearer."""
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
        or not credentials.credentials
    ):
        raise HTTPException(
            status_code=401,
            detail="Vui lòng đăng nhập để thực hiện yêu cầu này.",
            headers=BEARER_AUTH_HEADERS,
        )
    return decode_access_token(credentials.credentials, settings=settings)


def require_role(*allowed_roles: RoleLiteral) -> Callable[[TokenPrincipal], TokenPrincipal]:
    """Tạo dependency kiểm tra quyền truy cập theo tập vai trò được phép."""
    allowed = frozenset(allowed_roles)

    def _verify_role(
        principal: TokenPrincipal = Depends(get_current_principal),
    ) -> TokenPrincipal:
        if principal.role not in allowed:
            raise HTTPException(
                status_code=403,
                detail="Bạn không có quyền thực hiện thao tác này.",
            )
        return principal

    return _verify_role
