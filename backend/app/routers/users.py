"""Router REST API quản lý tài khoản nhân viên (chỉ dành cho chủ cửa hàng)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth_deps import CurrentUser, require_active_role
from app.database import get_inventory_db
from app.models.user import User
from app.schemas.auth import (
    StaffCreateRequest,
    StaffListResponse,
    StaffOut,
    StaffResponse,
    UserActiveRequest,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


def _to_staff_out(user: User) -> StaffOut:
    return StaffOut.model_validate(user)


@router.get("/staff", response_model=StaffListResponse)
def list_staff_endpoint(
    _owner: CurrentUser = Depends(require_active_role("owner")),
    db: Session = Depends(get_inventory_db),
) -> StaffListResponse:
    """Danh sách tài khoản nhân viên."""
    return StaffListResponse(data=[_to_staff_out(u) for u in user_service.list_staff(db)])


@router.post("/staff", response_model=StaffResponse, status_code=status.HTTP_201_CREATED)
def create_staff_endpoint(
    payload: StaffCreateRequest,
    _owner: CurrentUser = Depends(require_active_role("owner")),
    db: Session = Depends(get_inventory_db),
) -> StaffResponse:
    """Tạo tài khoản nhân viên (vai trò cố định `staff`)."""
    user = user_service.create_staff(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    return StaffResponse(data=_to_staff_out(user))


@router.patch("/{user_id}/active", response_model=StaffResponse)
def set_active_endpoint(
    user_id: int,
    payload: UserActiveRequest,
    owner: CurrentUser = Depends(require_active_role("owner")),
    db: Session = Depends(get_inventory_db),
) -> StaffResponse:
    """Khóa hoặc mở lại tài khoản; chặn khóa chính mình và chủ cuối cùng."""
    user = user_service.set_user_active(
        db=db,
        actor_id=owner.id,
        target_id=user_id,
        is_active=payload.is_active,
    )
    return StaffResponse(data=_to_staff_out(user))
