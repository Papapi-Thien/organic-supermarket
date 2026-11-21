"""Dịch vụ kiểm tra sức khỏe tiến trình và kết nối cơ sở dữ liệu nội bộ."""

from __future__ import annotations

import ipaddress
from collections.abc import Mapping
from typing import Any

from sqlalchemy import text

from app import database
from app.config import Settings

FORBIDDEN_PROXY_HEADERS: frozenset[str] = frozenset(
    {
        "cf-connecting-ip",
        "x-forwarded-for",
        "x-forwarded-proto",
        "x-forwarded-host",
        "x-real-ip",
        "forwarded",
        "cf-ray",
        "true-client-ip",
    }
)

ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "::1"})


def has_forbidden_proxy_headers(headers: Mapping[str, str]) -> bool:
    """Kiểm tra không phân biệt hoa thường xem request có chứa header proxy bị cấm hay không."""
    return any(header_name.lower() in FORBIDDEN_PROXY_HEADERS for header_name in headers.keys())


def is_loopback_client_host(client_host: str | None) -> bool:
    """Chỉ chấp nhận địa chỉ loopback trực tiếp 127.0.0.1 hoặc ::1 (kể cả dạng IPv4-mapped)."""
    if not client_host:
        return False
    try:
        ip_obj = ipaddress.ip_address(client_host.strip())
    except ValueError:
        return False
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        ip_obj = ip_obj.ipv4_mapped
    return str(ip_obj) in ALLOWED_LOOPBACK_HOSTS


def build_live_payload(settings: Settings) -> dict[str, Any]:
    """Tạo phản hồi trạng thái sống công khai của dịch vụ."""
    return {
        "success": True,
        "data": {
            "status": "healthy",
            "service": settings.APP_NAME,
            "environment": settings.ENVIRONMENT,
        },
    }


def evaluate_readiness(
    *,
    headers: Mapping[str, str],
    client_host: str | None,
    settings: Settings,
) -> tuple[int, dict[str, Any]]:
    """Kiểm tra bảo vệ loopback trước rồi mới xác minh kết nối cơ sở dữ liệu."""
    if has_forbidden_proxy_headers(headers) or not is_loopback_client_host(client_host):
        return (
            403,
            {
                "success": False,
                "error_code": "FORBIDDEN_LOOPBACK_ONLY",
                "message": "Endpoint này chỉ cho phép kiểm tra nội bộ trên máy chủ.",
            },
        )

    database_url = settings.DATABASE_URL.strip()
    if not database_url:
        if settings.is_production:
            return (
                503,
                {
                    "success": False,
                    "error_code": "DATABASE_UNAVAILABLE",
                    "message": "Chưa cấu hình kết nối cơ sở dữ liệu.",
                    "data": {
                        "status": "unready",
                        "database": "not_configured",
                    },
                },
            )
        return (
            200,
            {
                "success": True,
                "data": {
                    "status": "ready",
                    "database": "not_configured",
                },
            },
        )

    try:
        engine = database.get_engine(database_url)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return (
            503,
            {
                "success": False,
                "error_code": "DATABASE_UNAVAILABLE",
                "message": "Không thể kết nối cơ sở dữ liệu.",
                "data": {
                    "status": "unready",
                    "database": "unavailable",
                },
            },
        )

    return (
        200,
        {
            "success": True,
            "data": {
                "status": "ready",
                "database": "connected",
            },
        },
    )
