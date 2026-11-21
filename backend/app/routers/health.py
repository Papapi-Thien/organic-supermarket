"""Các cổng API kiểm tra trạng thái sống và mức độ sẵn sàng của backend."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.schemas.common import ErrorResponse, HealthLiveResponse, HealthReadyResponse
from app.services.health_service import build_live_payload, evaluate_readiness

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live", response_model=HealthLiveResponse)
def health_live(settings: Settings = Depends(get_settings)) -> dict[str, object]:
    """Kiểm tra công khai xem dịch vụ FastAPI đang hoạt động hay không."""
    return build_live_payload(settings)


@router.get(
    "/ready",
    responses={
        200: {"model": HealthReadyResponse},
        403: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
def health_ready(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> JSONResponse:
    """Kiểm tra kết nối cơ sở dữ liệu, chỉ chấp nhận gọi nội bộ từ loopback."""
    client_host = request.client.host if request.client is not None else None
    status_code, payload = evaluate_readiness(
        headers=request.headers,
        client_host=client_host,
        settings=settings,
    )
    return JSONResponse(status_code=status_code, content=payload)
