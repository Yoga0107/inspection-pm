import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_scoped_db, require_roles, enforce_plant_scope
from app.models.plant import UserRole
from app.models.checklist import ChecklistTemplate
from app.models.audit import AuditAction
from app.schemas.checklist import ChecklistTemplateCreate, ChecklistTemplateUpdate, ChecklistTemplateOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/checklist-templates", tags=["checklist"])


@router.get("", response_model=list[ChecklistTemplateOut])
def list_templates(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
    include_inactive: bool = True,
):
    """
    Endpoint tambahan (tidak eksplisit di PRD §9) supaya UI admin bisa memilih
    template saat membuat checklist item / jadwal -- tanpa ini tidak ada cara
    mengambil daftar template_id yang valid lewat API.
    """
    stmt = select(ChecklistTemplate).where(ChecklistTemplate.deleted_at.is_(None))
    if current_user.plant_id is not None:
        stmt = stmt.where(ChecklistTemplate.plant_id == current_user.plant_id)
    if not include_inactive:
        stmt = stmt.where(ChecklistTemplate.is_active.is_(True))
    return db.scalars(stmt.order_by(ChecklistTemplate.name)).all()


@router.post("", response_model=ChecklistTemplateOut, status_code=status.HTTP_201_CREATED)
def create_template(
    payload: ChecklistTemplateCreate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    plant_id = current_user.plant_id
    if plant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pilih plant target terlebih dahulu (corporate-level)")
    template = ChecklistTemplate(plant_id=plant_id, **payload.model_dump())
    db.add(template)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=plant_id, entity="checklist_templates",
                     entity_id=template.id, action=AuditAction.create, diff={"after": payload.model_dump(mode="json")})
    db.commit()
    db.refresh(template)
    return template


@router.patch("/{template_id}", response_model=ChecklistTemplateOut)
def update_template(
    template_id: uuid.UUID,
    payload: ChecklistTemplateUpdate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    template = db.get(ChecklistTemplate, template_id)
    if not template or template.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist template tidak ditemukan")
    enforce_plant_scope(current_user, template.plant_id)
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(template, field, value)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=template.plant_id, entity="checklist_templates",
                     entity_id=template.id, action=AuditAction.update, diff={"after": changes})
    db.commit()
    db.refresh(template)
    return template


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_template(
    template_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    """
    Soft delete template. Checklist item di bawah template ini TIDAK ikut soft-delete
    otomatis (biar histori tetap utuh) -- kalau ingin nonaktif total, nonaktifkan
    itemnya juga secara terpisah lewat DELETE /checklist-items/{id}.
    """
    template = db.get(ChecklistTemplate, template_id)
    if not template or template.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist template tidak ditemukan")
    enforce_plant_scope(current_user, template.plant_id)
    template.deleted_at = datetime.now(timezone.utc)
    template.deleted_by = current_user.id
    write_audit_log(db, actor_id=current_user.id, plant_id=template.plant_id, entity="checklist_templates",
                     entity_id=template.id, action=AuditAction.delete)
    db.commit()
    return None


@router.post("/{template_id}/restore", response_model=ChecklistTemplateOut)
def restore_template(
    template_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    template = db.get(ChecklistTemplate, template_id)
    if not template:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Checklist template tidak ditemukan")
    enforce_plant_scope(current_user, template.plant_id)
    template.deleted_at = None
    template.deleted_by = None
    write_audit_log(db, actor_id=current_user.id, plant_id=template.plant_id, entity="checklist_templates",
                     entity_id=template.id, action=AuditAction.restore)
    db.commit()
    db.refresh(template)
    return template
