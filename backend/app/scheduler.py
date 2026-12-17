"""Quản lý lịch chạy tự động bằng APScheduler theo múi giờ cấu hình."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

DAILY_ALERT_JOB_ID = "daily_expiry_alert"
SESSION_CLEANUP_JOB_ID = "session_cleanup"
SESSION_CLEANUP_HOUR = 3


def run_daily_expiry_alert_job() -> None:
    """Điểm nối tác vụ cảnh báo định kỳ hằng ngày để gắn nghiệp vụ ở các bước sau."""
    logger.info("Kích hoạt tác vụ định kỳ %s.", DAILY_ALERT_JOB_ID)


def run_session_cleanup_job() -> None:
    """Xóa phiên đăng nhập và mã đặt lại mật khẩu đã hết hạn hoặc bị thu hồi quá 7 ngày."""
    from sqlalchemy.orm import Session  # noqa: PLC0415

    from app.database import get_engine  # noqa: PLC0415
    from app.services.auth_service import cleanup_expired  # noqa: PLC0415

    settings = get_settings()
    if not settings.DATABASE_URL.strip():
        logger.info("Bỏ qua dọn phiên vì chưa cấu hình DATABASE_URL.")
        return
    try:
        engine = get_engine(settings.DATABASE_URL)
        with Session(bind=engine, autoflush=False, autocommit=False) as db:
            sessions_deleted, tokens_deleted = cleanup_expired(db, settings)
        logger.info("Đã dọn %s phiên và %s mã đặt lại cũ.", sessions_deleted, tokens_deleted)
    except Exception:  # noqa: BLE001 - tác vụ nền không được làm sập lịch
        logger.exception("Dọn phiên đăng nhập thất bại.")


def create_scheduler(settings: Settings | None = None) -> BackgroundScheduler:
    """Khởi tạo BackgroundScheduler và đăng ký sẵn lịch chạy hằng ngày (chưa start)."""
    s = settings if settings is not None else get_settings()
    tz = ZoneInfo(s.APP_TIMEZONE)
    scheduler = BackgroundScheduler(timezone=tz)
    trigger = CronTrigger(
        hour=s.ALERT_CRON_HOUR,
        minute=s.ALERT_CRON_MINUTE,
        timezone=tz,
    )
    scheduler.add_job(
        run_daily_expiry_alert_job,
        trigger=trigger,
        id=DAILY_ALERT_JOB_ID,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    scheduler.add_job(
        run_session_cleanup_job,
        trigger=CronTrigger(hour=SESSION_CLEANUP_HOUR, minute=0, timezone=tz),
        id=SESSION_CLEANUP_JOB_ID,
        replace_existing=True,
        coalesce=True,
        max_instances=1,
    )
    return scheduler


def start_scheduler(settings: Settings | None = None) -> BackgroundScheduler | None:
    """Khởi động lịch tự động khi SCHEDULER_ENABLED được bật."""
    s = settings if settings is not None else get_settings()
    if not s.SCHEDULER_ENABLED:
        return None
    scheduler = create_scheduler(s)
    scheduler.start()
    return scheduler


def shutdown_scheduler(scheduler: BackgroundScheduler | None) -> None:
    """Dừng lịch tự động an toàn khi tắt ứng dụng FastAPI."""
    if scheduler is not None and scheduler.running:
        scheduler.shutdown(wait=False)
