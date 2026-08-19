from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_scoped_db, require_roles
from app.models.plant import UserRole
from app.models.checklist import ChecklistTemplate

router = APIRouter(prefix="/checklist-templates", tags=["checklist"])


@router.get("")
def list_templates(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    """
    Endpoint tambahan (tidak eksplisit di PRD §9) supaya UI admin bisa memilih
    template saat membuat checklist item -- tanpa ini tidak ada cara mengambil
    daftar template_id yang valid lewat API.
    """
    stmt = select(ChecklistTemplate).where(ChecklistTemplate.deleted_at.is_(None))
    if current_user.plant_id is not None:
        stmt = stmt.where(ChecklistTemplate.plant_id == current_user.plant_id)
    templates = db.scalars(stmt).all()
    return [
        {"id": str(t.id), "name": t.name, "applies_to_level": t.applies_to_level, "asset_type": t.asset_type,
         "is_active": t.is_active, "version": t.version}
        for t in templates
    ]
