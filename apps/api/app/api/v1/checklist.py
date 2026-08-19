import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, get_scoped_db, require_roles, enforce_plant_scope
from app.models.plant import UserRole
from app.models.checklist import ChecklistItem, ChecklistItemThreshold, ChecklistTemplate
from app.models.audit import AuditAction
from app.schemas.checklist import (
    ChecklistItemCreate, ChecklistItemUpdate, ChecklistItemOut,
    ThresholdOut, ThresholdReplaceRequest,
)
from app.services.audit import write_audit_log

router = APIRouter(prefix="/checklist-items", tags=["checklist"])


@router.get("", response_model=list[ChecklistItemOut])
def list_items(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    asset_type: str | None = None,
):
    stmt = select(ChecklistItem).where(ChecklistItem.deleted_at.is_(None))
    if current_user.plant_id is not None:
        stmt = stmt.where(ChecklistItem.plant_id == current_user.plant_id)
    if asset_type:
        stmt = stmt.join(ChecklistTemplate, ChecklistTemplate.id == ChecklistItem.template_id).where(
            ChecklistTemplate.asset_type == asset_type
        )
    return db.scalars(stmt.order_by(ChecklistItem.seq)).all()


@router.post("", response_model=ChecklistItemOut, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ChecklistItemCreate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    template = db.get(ChecklistTemplate, payload.template_id)
    if not template or template.deleted_at is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "template_id tidak valid")
    enforce_plant_scope(current_user, template.plant_id)
    item = ChecklistItem(plant_id=template.plant_id, **payload.model_dump())
    db.add(item)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=item.plant_id, entity="checklist_items",
                     entity_id=item.id, action=AuditAction.create, diff={"after": payload.model_dump(mode="json")})
    db.commit()
    db.refresh(item)
    return item


@router.patch("/{item_id}", response_model=ChecklistItemOut)
def update_item(
    item_id: uuid.UUID,
    payload: ChecklistItemUpdate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    item = db.get(ChecklistItem, item_id)
    if not item or item.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist item tidak ditemukan")
    enforce_plant_scope(current_user, item.plant_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(item, field, value)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=item.plant_id, entity="checklist_items",
                     entity_id=item.id, action=AuditAction.update, diff={"after": changes})
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_item(
    item_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    item = db.get(ChecklistItem, item_id)
    if not item or item.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist item tidak ditemukan")
    enforce_plant_scope(current_user, item.plant_id)
    item.deleted_at = datetime.now(timezone.utc)
    item.deleted_by = current_user.id
    write_audit_log(db, actor_id=current_user.id, plant_id=item.plant_id, entity="checklist_items",
                     entity_id=item.id, action=AuditAction.delete)
    db.commit()
    return None


@router.post("/{item_id}/restore", response_model=ChecklistItemOut)
def restore_item(
    item_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    item = db.get(ChecklistItem, item_id)
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist item tidak ditemukan")
    enforce_plant_scope(current_user, item.plant_id)
    item.deleted_at = None
    item.deleted_by = None
    write_audit_log(db, actor_id=current_user.id, plant_id=item.plant_id, entity="checklist_items",
                     entity_id=item.id, action=AuditAction.restore)
    db.commit()
    db.refresh(item)
    return item


@router.get("/{item_id}/thresholds", response_model=list[ThresholdOut])
def get_thresholds(
    item_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    item = db.get(ChecklistItem, item_id)
    if not item or item.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist item tidak ditemukan")
    enforce_plant_scope(current_user, item.plant_id)
    stmt = select(ChecklistItemThreshold).where(
        ChecklistItemThreshold.item_id == item_id, ChecklistItemThreshold.deleted_at.is_(None)
    )
    return db.scalars(stmt).all()


@router.put("/{item_id}/thresholds", response_model=list[ThresholdOut])
def replace_thresholds(
    item_id: uuid.UUID,
    payload: ThresholdReplaceRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    item = db.get(ChecklistItem, item_id)
    if not item or item.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist item tidak ditemukan")
    enforce_plant_scope(current_user, item.plant_id)

    # Soft-delete pita lama, buat baru -- menjaga histori threshold versi sebelumnya.
    existing = db.scalars(
        select(ChecklistItemThreshold).where(
            ChecklistItemThreshold.item_id == item_id, ChecklistItemThreshold.deleted_at.is_(None)
        )
    ).all()
    for t in existing:
        t.deleted_at = datetime.now(timezone.utc)
        t.deleted_by = current_user.id

    created = []
    for band_in in payload.thresholds:
        t = ChecklistItemThreshold(plant_id=item.plant_id, item_id=item_id, **band_in.model_dump())
        db.add(t)
        created.append(t)

    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=item.plant_id, entity="checklist_item_thresholds",
                     entity_id=item.id, action=AuditAction.update,
                     diff={"after": [b.model_dump(mode="json") for b in payload.thresholds]})
    db.commit()
    for t in created:
        db.refresh(t)
    return created
