from datetime import date

from celery import Celery
from celery.schedules import crontab

from app.core.config import settings
from app.core.database import SessionLocal
from app.services.scheduling import generate_tasks_for_date, mark_overdue

celery_app = Celery(
    "plant_maintenance",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.task_routes = {}

# PRD §4.4 & §4.6: task harian dibuat tengah malam, overdue dicek tiap jam.
# Catatan: waktu di sini UTC server; penyesuaian timezone per-plant (kolom
# plants.timezone) untuk saat ini disederhanakan - lihat TODO di scheduling.py.
celery_app.conf.beat_schedule = {
    "generate-daily-tasks": {
        "task": "app.worker.generate_daily_tasks",
        "schedule": crontab(hour=0, minute=5),
    },
    "mark-overdue-tasks": {
        "task": "app.worker.mark_overdue_tasks",
        "schedule": crontab(minute=0),  # tiap jam
    },
}


@celery_app.task(name="app.worker.generate_daily_tasks")
def generate_daily_tasks(target_date_iso: str | None = None) -> dict:
    """
    Baca inspection_schedules aktif per plant, generate inspection_tasks untuk
    due_date = hari ini sesuai frequency (PRD §4.4). Idempotent - aman dipanggil ulang.
    """
    target_date = date.fromisoformat(target_date_iso) if target_date_iso else date.today()
    db = SessionLocal()
    try:
        return generate_tasks_for_date(db, target_date=target_date)
    finally:
        db.close()


@celery_app.task(name="app.worker.mark_overdue_tasks")
def mark_overdue_tasks(as_of_iso: str | None = None) -> dict:
    """Tandai task yang lewat due_date & belum submitted sebagai status=overdue (PRD §4.6)."""
    as_of = date.fromisoformat(as_of_iso) if as_of_iso else date.today()
    db = SessionLocal()
    try:
        count = mark_overdue(db, as_of=as_of)
        return {"marked_overdue": count}
    finally:
        db.close()
