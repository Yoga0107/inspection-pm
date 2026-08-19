import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, require_roles
from app.models.plant import UserRole
from app.models.audit import AuditLog
from app.schemas.finding import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=list[AuditLogOut])
def list_audit_logs(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager, UserRole.superadmin))],
    entity: str | None = None,
    entity_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    from_: datetime | None = None,
    to: datetime | None = None,
):
    """
    Read-only bagi Planner/Manager (PRD §4.8, §9). Corporate-level lihat semua plant,
    plant-level otomatis dibatasi ke plant_id miliknya.
    """
    stmt = select(AuditLog)
    if current_user.plant_id is not None:
        stmt = stmt.where(AuditLog.plant_id == current_user.plant_id)
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if actor_id:
        stmt = stmt.where(AuditLog.actor_id == actor_id)
    if from_:
        stmt = stmt.where(AuditLog.created_at >= from_)
    if to:
        stmt = stmt.where(AuditLog.created_at <= to)
    return db.scalars(stmt.order_by(AuditLog.created_at.desc()).limit(500)).all()