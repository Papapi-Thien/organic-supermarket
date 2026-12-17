"""Dependency xác thực theo phiên trong CSDL và kiểm tra vai trò cho các router."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_inventory_db
from app.schemas.auth import RoleLiteral, TokenPrincipal
from app.security import get_current_principal
from app.services.auth_service import validate_session


@dataclass(frozen=True)
class CurrentUser:
    """Người dùng đã xác thực, lấy từ CSDL (vai trò theo CSDL, không theo token)."""

    id: int
    email: str
    full_name: str
    role: RoleLiteral
    session_id: uuid.UUID


def get_current_user(
    principal: TokenPrincipal = Depends(get_current_principal),
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> CurrentUser:
    """Xác thực JWT, kiểm tra phiên còn sống và tài khoản còn hoạt động (401 nếu không)."""
    user, session = validate_session(db, settings, principal.sid, principal.sub)
    return CurrentUser(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,  # type: ignore[arg-type]
        session_id=session.id,
    )


def require_active_role(*allowed_roles: RoleLiteral) -> Callable[[CurrentUser], CurrentUser]:
    """Yêu cầu người dùng đăng nhập hợp lệ và có vai trò nằm trong danh sách được phép (403)."""
    allowed = frozenset(allowed_roles)

    def _verify(current: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current.role not in allowed:
            raise HTTPException(
                status_code=403,
                detail="Bạn không có quyền thực hiện thao tác này.",
            )
        return current

    return _verify
