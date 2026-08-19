import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, get_current_user, require_roles
from app.models.plant import Plant, UserRole
from app.models.audit import AuditAction
from app.schemas.common import PlantCreate, PlantUpdate, PlantOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/plants", tags=["plants"])


@router.get("", response_model=list[PlantOut])
def list_plants(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    stmt = select(Plant).where(Plant.deleted_at.is_(None))
    # User corporate lihat semua plant; user plant-level hanya lihat miliknya (PRD §13.7).
    if current_user.plant_id is not None:
        stmt = stmt.where(Plant.id == current_user.plant_id)
    return db.scalars(stmt).all()


@router.post("", response_model=PlantOut, status_code=status.HTTP_201_CREATED)
def create_plant(
    payload: PlantCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.superadmin))],
):
    plant = Plant(**payload.model_dump())
    db.add(plant)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=None, entity="plants", entity_id=plant.id,
                     action=AuditAction.create, diff={"after": payload.model_dump()})
    db.commit()
    db.refresh(plant)
    return plant


@router.patch("/{plant_id}", response_model=PlantOut)
def update_plant(
    plant_id: uuid.UUID,
    payload: PlantUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.superadmin))],
):
    plant = db.get(Plant, plant_id)
    if not plant or plant.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plant tidak ditemukan")
    before = {"name": plant.name, "timezone": plant.timezone, "address": plant.address, "is_active": plant.is_active}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(plant, field, value)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=None, entity="plants", entity_id=plant.id,
                     action=AuditAction.update, diff={"before": before, "after": payload.model_dump(exclude_unset=True)})
    db.commit()
    db.refresh(plant)
    return plant


@router.delete("/{plant_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plant(
    plant_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.superadmin))],
):
    plant = db.get(Plant, plant_id)
    if not plant or plant.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Plant tidak ditemukan")
    from datetime import datetime, timezone
    plant.deleted_at = datetime.now(timezone.utc)
    plant.deleted_by = current_user.id
    write_audit_log(db, actor_id=current_user.id, plant_id=None, entity="plants", entity_id=plant.id,
                     action=AuditAction.delete)
    db.commit()
    return None