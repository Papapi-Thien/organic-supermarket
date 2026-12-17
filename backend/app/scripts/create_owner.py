"""Tạo tài khoản chủ cửa hàng đầu tiên.

Chạy một lần từ thư mục backend:

    python -m app.scripts.create_owner

Email, họ tên và mật khẩu được hỏi lúc chạy; mật khẩu không hiện trên màn hình và không ghi ra file.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_engine, get_local_dev_sqlite_path
from app.models import Base, User
from app.schemas.auth import StaffCreateRequest
from app.security import hash_password
from app.services.auth_service import get_user_by_email


def _open_session() -> Session:
    settings = get_settings()
    if settings.DATABASE_URL.strip():
        engine = get_engine(settings.DATABASE_URL)
    elif settings.ENVIRONMENT.strip().lower() == "development":
        engine = get_engine(f"sqlite:///{get_local_dev_sqlite_path().resolve().as_posix()}")
        Base.metadata.create_all(bind=engine)
    else:
        raise SystemExit("Chưa cấu hình DATABASE_URL trong backend/.env.")
    return Session(bind=engine, autoflush=False, autocommit=False)


def main(argv: list[str] | None = None) -> int:
    """Hỏi thông tin rồi tạo tài khoản chủ; từ chối nếu đã có chủ (trừ khi dùng --force)."""
    parser = argparse.ArgumentParser(description="Tạo tài khoản chủ cửa hàng đầu tiên.")
    parser.add_argument("--email", help="Email đăng nhập (bỏ trống để nhập lúc chạy).")
    parser.add_argument("--name", help="Họ và tên (bỏ trống để nhập lúc chạy).")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Vẫn tạo thêm chủ dù đã có chủ đang hoạt động.",
    )
    args = parser.parse_args(argv)

    with _open_session() as db:
        owners = db.scalar(select(func.count()).select_from(User).where(User.role == "owner")) or 0
        if owners > 0 and not args.force:
            print("Đã có tài khoản chủ cửa hàng. Dùng --force nếu thật sự cần tạo thêm.")
            return 1

        email = args.email or input("Email chủ cửa hàng: ")
        name = args.name or input("Họ và tên: ")
        password = getpass.getpass("Mật khẩu (tối thiểu 8 ký tự): ")
        if password != getpass.getpass("Nhập lại mật khẩu: "):
            print("Hai lần nhập mật khẩu không khớp.")
            return 1

        try:
            data = StaffCreateRequest(full_name=name, email=email, password=password)
        except ValidationError as exc:
            for err in exc.errors():
                print(f"- {str(err.get('msg', '')).removeprefix('Value error, ')}")
            return 1

        if get_user_by_email(db, data.email) is not None:
            print("Email này đã tồn tại trong hệ thống.")
            return 1

        db.add(
            User(
                email=data.email,
                full_name=data.full_name,
                password_hash=hash_password(data.password),
                role="owner",
                is_active=True,
            )
        )
        db.commit()
    print(f"Đã tạo tài khoản chủ cửa hàng: {data.email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
