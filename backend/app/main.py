"""Điểm vào chính khởi tạo ứng dụng FastAPI, CORS, vòng đời scheduler và router."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.routers import health
from app.scheduler import shutdown_scheduler, start_scheduler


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

    application.add_middleware(
        CORSMiddleware,
        allow_origins=s.CORS_ORIGINS,
        allow_credentials=("*" not in s.CORS_ORIGINS),
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health.router, prefix=s.API_V1_PREFIX)
    return application


app = create_app()
