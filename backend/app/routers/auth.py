"""Router REST API cho đăng nhập, đăng xuất, đăng ký và quản lý mật khẩu."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from sqlalchemy.orm import Session

from app.auth_deps import CurrentUser, get_current_user
from app.config import Settings, get_settings
from app.database import get_inventory_db
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginData,
    LoginRequest,
    LoginResponse,
    MessageData,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    UserResponse,
)
from app.services import auth_service
from app.services.auth_service import FORGOT_PASSWORD_MESSAGE

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
def login_endpoint(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> LoginResponse:
    """Đăng nhập bằng email và mật khẩu; mọi lỗi đều trả cùng một thông báo 401."""
    token, expires_at, user = auth_service.login(
        db=db,
        settings=settings,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
    )
    return LoginResponse(
        data=LoginData(
            access_token=token,
            expires_at=expires_at,
            user=UserOut.model_validate(user),
        )
    )


@router.post("/logout", response_model=MessageResponse)
def logout_endpoint(
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_inventory_db),
) -> MessageResponse:
    """Đăng xuất: thu hồi phiên hiện tại."""
    auth_service.logout(db, current.session_id)
    return MessageResponse(data=MessageData(message="Đã đăng xuất."))


@router.get("/me", response_model=UserResponse)
def me_endpoint(current: CurrentUser = Depends(get_current_user)) -> UserResponse:
    """Trả về thông tin người dùng đang đăng nhập."""
    return UserResponse(
        data=UserOut(
            id=current.id,
            email=current.email,
            full_name=current.full_name,
            role=current.role,
        )
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_endpoint(
    payload: RegisterRequest,
    db: Session = Depends(get_inventory_db),
) -> UserResponse:
    """Khách tự đăng ký; vai trò luôn là khách hàng."""
    user = auth_service.register_customer(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    return UserResponse(data=UserOut.model_validate(user))


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password_endpoint(
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_inventory_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Luôn trả cùng một thông điệp dù email có tồn tại hay không."""
    pending = auth_service.request_password_reset(db=db, settings=settings, email=payload.email)
    if pending is not None:
        background_tasks.add_task(auth_service.deliver_reset_email, pending, settings)
    return MessageResponse(data=MessageData(message=FORGOT_PASSWORD_MESSAGE))


@router.post("/reset-password", response_model=MessageResponse)
def reset_password_endpoint(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_inventory_db),
) -> MessageResponse:
    """Đặt lại mật khẩu bằng mã trong email (còn hạn, dùng một lần)."""
    auth_service.reset_password(db=db, token=payload.token, new_password=payload.new_password)
    return MessageResponse(
        data=MessageData(message="Đã đặt lại mật khẩu. Vui lòng đăng nhập bằng mật khẩu mới.")
    )


@router.post("/change-password", response_model=MessageResponse)
def change_password_endpoint(
    payload: ChangePasswordRequest,
    current: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_inventory_db),
) -> MessageResponse:
    """Đổi mật khẩu khi đang đăng nhập; các thiết bị khác bị đăng xuất."""
    user = db.get(User, current.id)
    assert user is not None
    auth_service.change_password(
        db=db,
        user=user,
        current_session_id=current.session_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
    )
    return MessageResponse(
        data=MessageData(message="Đã đổi mật khẩu. Các thiết bị khác đã bị đăng xuất.")
    )
