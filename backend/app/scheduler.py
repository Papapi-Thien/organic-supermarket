"""Quản lý lịch chạy tự động bằng APScheduler theo múi giờ cấu hình."""

from __future__ import annotations

import logging
from zoneinfo import ZoneInfo

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

DAILY_ALERT_JOB_ID = "daily_expiry_alert"


def run_daily_expiry_alert_job() -> None:
    """Điểm nối tác vụ cảnh báo định kỳ hằng ngày để gắn nghiệp vụ ở các bước sau."""
    logger.info("Kích hoạt tác vụ định kỳ %s.", DAILY_ALERT_JOB_ID)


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
