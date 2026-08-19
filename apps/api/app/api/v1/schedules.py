import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, get_scoped_db, require_roles, enforce_plant_scope
from app.models.plant import UserRole
from app.models.schedule import InspectionSchedule
from app.models.audit import AuditAction
from app.schemas.schedule import ScheduleCreate, ScheduleUpdate, ScheduleOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/schedules", tags=["schedules"])


@router.get("", response_model=list[ScheduleOut])
def list_schedules(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    asset_node_id: uuid.UUID | None = None,
):
    stmt = select(InspectionSchedule).where(InspectionSchedule.deleted_at.is_(None))
    if current_user.plant_id is not None:
        stmt = stmt.where(InspectionSchedule.plant_id == current_user.plant_id)
    if asset_node_id:
        stmt = stmt.where(InspectionSchedule.asset_node_id == asset_node_id)
    return db.scalars(stmt).all()


@router.post("", response_model=ScheduleOut, status_code=status.HTTP_201_CREATED)
def create_schedule(
    payload: ScheduleCreate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    plant_id = current_user.plant_id
    if plant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pilih plant target terlebih dahulu (corporate-level)")
    schedule = InspectionSchedule(plant_id=plant_id, created_by_id=current_user.id, **payload.model_dump())
    db.add(schedule)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=plant_id, entity="inspection_schedules",
                     entity_id=schedule.id, action=AuditAction.create, diff={"after": payload.model_dump(mode="json")})
    db.commit()
    db.refresh(schedule)
    return schedule


@router.patch("/{schedule_id}", response_model=ScheduleOut)
def update_schedule(
    schedule_id: uuid.UUID,
    payload: ScheduleUpdate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    schedule = db.get(InspectionSchedule, schedule_id)
    if not schedule or schedule.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Jadwal tidak ditemukan")
    enforce_plant_scope(current_user, schedule.plant_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(schedule, field, value)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=schedule.plant_id, entity="inspection_schedules",
                     entity_id=schedule.id, action=AuditAction.update, diff={"after": changes})
    db.commit()
    db.refresh(schedule)
    return schedule


@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_schedule(
    schedule_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    schedule = db.get(InspectionSchedule, schedule_id)
    if not schedule or schedule.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Jadwal tidak ditemukan")
    enforce_plant_scope(current_user, schedule.plant_id)
    schedule.deleted_at = datetime.now(timezone.utc)
    schedule.deleted_by = current_user.id
    write_audit_log(db, actor_id=current_user.id, plant_id=schedule.plant_id, entity="inspection_schedules",
                     entity_id=schedule.id, action=AuditAction.delete)
    db.commit()
    return None
