"""Nghiệp vụ quản lý tài khoản nhân viên và dữ liệu người dùng mẫu cho môi trường phát triển."""

from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User
from app.security import hash_password
from app.services.auth_service import get_user_by_email, revoke_user_sessions, utcnow

DUPLICATE_EMAIL_MESSAGE = "Email này đã được đăng ký. Hãy dùng email khác."

SAMPLE_USERS: tuple[tuple[str, str, str, str], ...] = (
    ("owner@auaufood.vn", "Owner@12345", "Nguyễn Thu Hà", "owner"),
    ("staff@auaufood.vn", "Staff@12345", "Trần Văn Nam", "staff"),
    ("customer@auaufood.vn", "Customer@12345", "Lê Minh Anh", "customer"),
)


def list_staff(db: Session) -> list[User]:
    """Liệt kê tài khoản nhân viên, mới tạo xếp trước."""
    return list(
        db.scalars(
            select(User)
            .where(User.role == "staff")
            .order_by(User.created_at.desc(), User.id.desc())
        )
    )


def create_staff(db: Session, full_name: str, email: str, password: str) -> User:
    """Chủ cửa hàng tạo tài khoản nhân viên với mật khẩu ban đầu."""
    if get_user_by_email(db, email) is not None:
        raise HTTPException(status_code=409, detail=DUPLICATE_EMAIL_MESSAGE)
    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role="staff",
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=DUPLICATE_EMAIL_MESSAGE) from exc
    db.refresh(user)
    return user


def set_user_active(db: Session, actor_id: int, target_id: int, is_active: bool) -> User:
    """Khóa hoặc mở lại tài khoản; chặn khóa chính mình hoặc khóa chủ cuối cùng."""
    target = db.get(User, target_id)
    if target is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy tài khoản.")
    if not is_active:
        if target.id == actor_id:
            raise HTTPException(status_code=409, detail="Không thể khóa chính mình.")
        if target.role == "owner" and target.is_active:
            active_owners = db.scalar(
                select(func.count())
                .select_from(User)
                .where(User.role == "owner", User.is_active.is_(True))
            )
            if (active_owners or 0) <= 1:
                raise HTTPException(
                    status_code=409,
                    detail="Không thể khóa chủ cửa hàng cuối cùng.",
                )
    target.is_active = is_active
    if not is_active:
        revoke_user_sessions(db, target.id, utcnow())
    db.commit()
    db.refresh(target)
    return target


def seed_sample_users_if_empty(db: Session) -> int:
    """Nạp 3 tài khoản mẫu (chủ, nhân viên, khách) khi bảng users trống, chỉ để phát triển."""
    if db.scalar(select(User.id).limit(1)) is not None:
        return 0
    for email, password, full_name, role in SAMPLE_USERS:
        db.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role=role,
                is_active=True,
            )
        )
    db.commit()
    return len(SAMPLE_USERS)
