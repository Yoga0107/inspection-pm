from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import CurrentUser, get_current_user, get_scoped_db
from app.models.notification import PushSubscription

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/vapid-public-key")
def get_vapid_public_key():
    """Dipanggil frontend/PWA sebelum melakukan `pushManager.subscribe()`."""
    return {"public_key": settings.VAPID_PUBLIC_KEY}


class PushKeys(BaseModel):
    p256dh: str
    auth: str


class SubscribeRequest(BaseModel):
    endpoint: str
    keys: PushKeys


@router.post("/subscribe", status_code=status.HTTP_204_NO_CONTENT)
def subscribe(
    payload: SubscribeRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    if current_user.plant_id is None:
        # Notifikasi push saat ini ditujukan untuk role plant-level (supervisor/planner_manager plant).
        return None
    existing = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint))
    if existing:
        existing.user_id = current_user.id
        existing.p256dh_key = payload.keys.p256dh
        existing.auth_key = payload.keys.auth
    else:
        db.add(PushSubscription(
            plant_id=current_user.plant_id, user_id=current_user.id, endpoint=payload.endpoint,
            p256dh_key=payload.keys.p256dh, auth_key=payload.keys.auth,
        ))
    db.commit()
    return None


class UnsubscribeRequest(BaseModel):
    endpoint: str


@router.post("/unsubscribe", status_code=status.HTTP_204_NO_CONTENT)
def unsubscribe(
    payload: UnsubscribeRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    existing = db.scalar(
        select(PushSubscription).where(
            PushSubscription.endpoint == payload.endpoint, PushSubscription.user_id == current_user.id
        )
    )
    if existing:
        db.delete(existing)
        db.commit()
    return None
