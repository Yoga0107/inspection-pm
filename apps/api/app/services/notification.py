import json
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.notification import PushSubscription
from app.models.plant import User, UserRole

logger = logging.getLogger(__name__)


def send_push_to_user(db: Session, *, user_id, title: str, body: str, data: dict | None = None) -> int:
    """
    Kirim Web Push ke semua subscription milik satu user. Mengembalikan jumlah
    yang berhasil terkirim. Subscription yang sudah expired (410 Gone) dihapus.
    """
    try:
        from pywebpush import webpush, WebPushException
    except ImportError:
        logger.warning("pywebpush belum terpasang - push notification dilewati (lihat requirements.txt)")
        return 0

    if not settings.VAPID_PRIVATE_KEY:
        logger.warning("VAPID_PRIVATE_KEY belum dikonfigurasi - push notification dilewati")
        return 0

    subs = db.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id)).all()
    sent = 0
    payload = json.dumps({"title": title, "body": body, "data": data or {}})

    for sub in subs:
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh_key, "auth": sub.auth_key},
                },
                data=payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": f"mailto:{settings.VAPID_CONTACT_EMAIL}"},
            )
            sent += 1
        except WebPushException as exc:
            status_code = getattr(exc.response, "status_code", None)
            if status_code in (404, 410):
                # Endpoint tidak berlaku lagi (browser unsubscribe) - bersihkan dari DB.
                db.delete(sub)
            else:
                logger.warning("Gagal kirim push ke user %s: %s", user_id, exc)
    return sent


def notify_super_critical_finding(db: Session, *, plant_id, task_id, asset_node_id, item_label: str) -> None:
    """
    PRD §4.5: temuan Super Critical wajib memicu notifikasi ke Supervisor DAN
    Planner/Manager plant terkait secara bersamaan.
    """
    recipients = db.scalars(
        select(User).where(
            User.plant_id == plant_id,
            User.role.in_([UserRole.supervisor, UserRole.planner_manager]),
            User.is_active.is_(True),
            User.deleted_at.is_(None),
        )
    ).all()

    title = "⚠️ Temuan Super Critical"
    body = f"Item '{item_label}' pada task inspeksi memerlukan tindakan segera."
    data = {"type": "super_critical_finding", "task_id": str(task_id), "asset_node_id": str(asset_node_id)}

    for user in recipients:
        send_push_to_user(db, user_id=user.id, title=title, body=body, data=data)
