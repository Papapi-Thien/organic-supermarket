"""Điểm vào chính khởi tạo ứng dụng FastAPI, CORS, vòng đời scheduler và router."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.routers import auth, catalog, health, lots, users
from app.scheduler import shutdown_scheduler, start_scheduler

_FIELD_LABELS_VI: dict[str, str] = {
    "sku": "Mã SKU",
    "quantity": "Số lượng",
    "expires_at": "Ngày hết hạn",
    "status": "Bộ lọc trạng thái",
    "search": "Từ khóa tìm kiếm",
    "category": "Nhóm hàng",
    "email": "Email",
    "password": "Mật khẩu",
    "full_name": "Họ và tên",
    "current_password": "Mật khẩu hiện tại",
    "new_password": "Mật khẩu mới",
    "token": "Mã đặt lại mật khẩu",
    "is_active": "Trạng thái tài khoản",
}


def _translate_validation_error(err: dict[str, Any]) -> dict[str, Any]:
    """Dịch các lỗi xác thực chuẩn của FastAPI/Pydantic sang tiếng Việt dễ hiểu."""
    err_type = str(err.get("type", ""))
    raw_msg = str(err.get("msg", "")).strip()
    loc = err.get("loc") or ()
    field_key = str(loc[-1]) if loc else ""
    field_label = _FIELD_LABELS_VI.get(field_key, field_key or "Trường dữ liệu")

    if err_type == "missing":
        msg = f"Thiếu trường bắt buộc: {field_label}."
    elif err_type in {"int_parsing", "int_type"}:
        msg = f"{field_label} phải là số nguyên hợp lệ."
    elif err_type in {"date_from_datetime_parsing", "date_parsing", "date_type"}:
        msg = f"{field_label} không hợp lệ, vui lòng dùng định dạng YYYY-MM-DD."
    elif err_type in {"string_too_short", "string_too_long"}:
        msg = f"{field_label} chưa hợp lệ về độ dài."
    elif err_type == "bool_parsing" or err_type == "bool_type":
        msg = f"{field_label} phải là giá trị đúng hoặc sai."
    elif err_type == "string_type":
        msg = f"{field_label} phải là chuỗi ký tự hợp lệ."
    elif err_type == "literal_error":
        msg = f"Giá trị của {field_label} không hợp lệ."
    elif err_type == "json_invalid":
        msg = "Nội dung JSON gửi lên không đúng định dạng."
    elif err_type == "model_attributes_type" or err_type == "dict_type":
        msg = "Dữ liệu gửi lên phải là một đối tượng JSON hợp lệ."
    elif raw_msg.startswith("Value error, "):
        msg = raw_msg[len("Value error, ") :]
    else:
        msg = raw_msg or "Dữ liệu nhập vào chưa hợp lệ."

    return {
        "type": err_type,
        "loc": list(loc),
        "msg": msg,
    }


def handle_request_validation_error(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Trả phản hồi 422 chuẩn tiếng Việt cho mọi lỗi kiểm tra dữ liệu đầu vào."""
    translated = [_translate_validation_error(err) for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": translated})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Khởi tạo thực thể FastAPI theo cấu hình được truyền vào hoặc cấu hình động."""
    s = settings if settings is not None else get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        active_settings = settings if settings is not None else get_settings()
        scheduler = start_scheduler(active_settings)
        application.state.scheduler = scheduler
        try:
            yield
        finally:
            shutdown_scheduler(scheduler)
            application.state.scheduler = None

    application = FastAPI(
        title=s.APP_NAME,
        version="0.1.0",
        lifespan=lifespan,
    )

    if settings is not None:
        application.dependency_overrides[get_settings] = lambda: settings

    application.add_exception_handler(
        RequestValidationError,
        handle_request_validation_error,  # type: ignore[arg-type]
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=s.CORS_ORIGINS,
        allow_credentials=("*" not in s.CORS_ORIGINS),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router, prefix=s.API_V1_PREFIX)
    application.include_router(lots.router, prefix=s.API_V1_PREFIX)
    application.include_router(catalog.router, prefix=s.API_V1_PREFIX)
    application.include_router(auth.router, prefix=s.API_V1_PREFIX)
    application.include_router(users.router, prefix=s.API_V1_PREFIX)
    return application


app = create_app()
