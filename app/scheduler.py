from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.config import settings
from app.logging.audit_logger import get_logger
from app.services.evaluation_service import evaluate_all_accounts


logger = get_logger(__name__)


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone=settings.scheduler.timezone)
    trigger = CronTrigger(hour=settings.scheduler.hour, minute=settings.scheduler.minute)
    scheduler.add_job(evaluate_all_accounts, trigger=trigger, id="daily_evaluation", replace_existing=True)
    scheduler.start()
    logger.info(
        "Scheduler started",
        extra={
            "timezone": settings.scheduler.timezone,
            "hour": settings.scheduler.hour,
            "minute": settings.scheduler.minute,
        },
    )
    return scheduler
