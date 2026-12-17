"""Khuôn dữ liệu xác thực JWT, vai trò người dùng, đăng nhập, mật khẩu và quản lý nhân viên."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

RoleLiteral = Literal["owner", "staff", "customer"]

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_BYTES = 72
MAX_EMAIL_LENGTH = 255
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: object) -> str:
    """Chuẩn hóa email về chữ thường, bỏ khoảng trắng thừa và kiểm tra định dạng cơ bản."""
    if not isinstance(value, str):
        raise ValueError("Email phải là chuỗi ký tự hợp lệ.")
    cleaned = value.strip().lower()
    if not cleaned:
        raise ValueError("Vui lòng nhập email.")
    if len(cleaned) > MAX_EMAIL_LENGTH or not _EMAIL_PATTERN.match(cleaned):
        raise ValueError("Email không hợp lệ.")
    return cleaned


def validate_new_password(value: object) -> str:
    """Kiểm tra mật khẩu mới: tối thiểu 8 ký tự và tối đa 72 byte UTF-8 (giới hạn bcrypt)."""
    if not isinstance(value, str):
        raise ValueError("Mật khẩu phải là chuỗi ký tự hợp lệ.")
    if len(value) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Mật khẩu cần tối thiểu {MIN_PASSWORD_LENGTH} ký tự.")
    if len(value.encode("utf-8")) > MAX_PASSWORD_BYTES:
        raise ValueError("Mật khẩu không được vượt quá 72 byte theo chuẩn mã hóa UTF-8.")
    return value


def _clean_full_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Họ và tên phải là chuỗi ký tự hợp lệ.")
    cleaned = " ".join(value.split())
    if not cleaned:
        raise ValueError("Vui lòng nhập họ và tên.")
    if len(cleaned) > 255:
        raise ValueError("Họ và tên không được dài quá 255 ký tự.")
    return cleaned


class TokenPrincipal(BaseModel):
    """Thông tin định danh trích xuất từ JWT đã xác thực hợp lệ."""

    sub: str = Field(min_length=1)
    role: RoleLiteral
    exp: int
    sid: str | None = None


class LoginRequest(BaseModel):
    """Dữ liệu đăng nhập; không kiểm tra định dạng chặt để mọi lỗi đều trả cùng một thông báo."""

    email: str = Field(min_length=1, max_length=MAX_EMAIL_LENGTH)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.strip().lower()


class RegisterRequest(BaseModel):
    """Dữ liệu khách tự đăng ký; mọi trường `role` gửi lên đều bị bỏ qua."""

    full_name: str
    email: str
    password: str

    @field_validator("full_name", mode="before")
    @classmethod
    def check_full_name(cls, value: object) -> str:
        return _clean_full_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: object) -> str:
        return normalize_email(value)

    @field_validator("password", mode="before")
    @classmethod
    def check_password(cls, value: object) -> str:
        return validate_new_password(value)


class ForgotPasswordRequest(BaseModel):
    """Dữ liệu yêu cầu gửi đường dẫn đặt lại mật khẩu."""

    email: str

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: object) -> str:
        return normalize_email(value)


class ResetPasswordRequest(BaseModel):
    """Dữ liệu đặt lại mật khẩu bằng mã nhận qua email."""

    token: str = Field(min_length=1, max_length=256)
    new_password: str

    @field_validator("new_password", mode="before")
    @classmethod
    def check_password(cls, value: object) -> str:
        return validate_new_password(value)


class ChangePasswordRequest(BaseModel):
    """Dữ liệu đổi mật khẩu khi đang đăng nhập."""

    current_password: str = Field(min_length=1, max_length=256)
    new_password: str

    @field_validator("new_password", mode="before")
    @classmethod
    def check_password(cls, value: object) -> str:
        return validate_new_password(value)


class StaffCreateRequest(BaseModel):
    """Dữ liệu chủ cửa hàng tạo tài khoản nhân viên (vai trò luôn là `staff`)."""

    full_name: str
    email: str
    password: str

    @field_validator("full_name", mode="before")
    @classmethod
    def check_full_name(cls, value: object) -> str:
        return _clean_full_name(value)

    @field_validator("email", mode="before")
    @classmethod
    def check_email(cls, value: object) -> str:
        return normalize_email(value)

    @field_validator("password", mode="before")
    @classmethod
    def check_password(cls, value: object) -> str:
        return validate_new_password(value)


class UserActiveRequest(BaseModel):
    """Dữ liệu khóa hoặc mở lại một tài khoản."""

    is_active: bool


class UserOut(BaseModel):
    """Thông tin người dùng trả về cho giao diện, không bao giờ chứa mật khẩu."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: RoleLiteral


class StaffOut(BaseModel):
    """Một dòng trong danh sách quản lý nhân viên."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: RoleLiteral
    is_active: bool
    created_at: datetime


class LoginData(BaseModel):
    """Gói dữ liệu đăng nhập thành công."""

    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    user: UserOut


class LoginResponse(BaseModel):
    """Phản hồi thành công cho endpoint đăng nhập."""

    success: Literal[True] = True
    data: LoginData


class UserResponse(BaseModel):
    """Phản hồi thành công trả về một người dùng."""

    success: Literal[True] = True
    data: UserOut


class StaffResponse(BaseModel):
    """Phản hồi thành công trả về một nhân viên."""

    success: Literal[True] = True
    data: StaffOut


class StaffListResponse(BaseModel):
    """Phản hồi thành công trả về danh sách nhân viên."""

    success: Literal[True] = True
    data: list[StaffOut]


class MessageData(BaseModel):
    """Thông điệp ngắn gửi cho người dùng."""

    message: str


class MessageResponse(BaseModel):
    """Phản hồi thành công chỉ chứa một thông điệp."""

    success: Literal[True] = True
    data: MessageData
