import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, get_scoped_db, enforce_plant_scope
from app.models.finding import Finding
from app.schemas.finding import FindingOut, FindingUpdate

router = APIRouter(prefix="/findings", tags=["findings"])


@router.get("", response_model=list[FindingOut])
def list_findings(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    status_: str | None = None,
    severity: str | None = None,
):
    stmt = select(Finding)
    if current_user.plant_id is not None:
        stmt = stmt.where(Finding.plant_id == current_user.plant_id)
    if status_:
        stmt = stmt.where(Finding.status == status_)
    if severity:
        stmt = stmt.where(Finding.severity == severity)
    return db.scalars(stmt.order_by(Finding.created_at.desc())).all()


@router.patch("/{finding_id}", response_model=FindingOut)
def update_finding(
    finding_id: uuid.UUID,
    payload: FindingUpdate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding tidak ditemukan")
    enforce_plant_scope(current_user, finding.plant_id)
    finding.status = payload.status
    if payload.status.value == "closed":
        from datetime import datetime, timezone
        finding.closed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(finding)
    return finding
