import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_current_user, get_scoped_db, enforce_plant_scope, require_roles
from app.models.finding import Finding, FindingResolution, FindingStatus, FindingResolutionDecision
from app.models.task import InspectionTask, InspectionResult, InspectionPhoto
from app.models.checklist import ChecklistItem
from app.models.asset import AssetNode
from app.models.plant import User, UserRole
from app.schemas.finding import (
    FindingOut,
    FindingUpdate,
    FindingDetailOut,
    FindingResultContext,
    FindingTaskContext,
    FindingResolutionOut,
    FindingResolutionCreate,
    FindingResolutionFeedback,
)

router = APIRouter(prefix="/findings", tags=["findings"])


def _asset_path_label(db: Session, asset_node_id: uuid.UUID) -> str:
    names: list[str] = []
    node = db.get(AssetNode, asset_node_id)
    while node:
        names.insert(0, node.name)
        node = db.get(AssetNode, node.parent_id) if node.parent_id else None
    return " / ".join(names)


def _resolution_out(db: Session, r: FindingResolution) -> FindingResolutionOut:
    proposer = db.get(User, r.proposed_by)
    reviewer = db.get(User, r.reviewed_by) if r.reviewed_by else None
    return FindingResolutionOut(
        id=r.id,
        finding_id=r.finding_id,
        proposed_by=r.proposed_by,
        proposed_by_name=proposer.full_name if proposer else "-",
        proposed_solution=r.proposed_solution,
        decision=r.decision,
        reviewed_by=r.reviewed_by,
        reviewed_by_name=reviewer.full_name if reviewer else None,
        reviewed_at=r.reviewed_at,
        feedback_note=r.feedback_note,
        created_at=r.created_at,
    )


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


@router.get("/{finding_id}", response_model=FindingDetailOut)
def get_finding_detail(
    finding_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    """
    Detail lengkap satu abnormality: konteks equipment & checklist item, nilai yang
    memicu finding, narasi laporan teknisi (general_condition/findings_note/
    temporary_action), foto, dan seluruh riwayat pengajuan solusi + feedback atasan.
    """
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding tidak ditemukan")
    enforce_plant_scope(current_user, finding.plant_id)

    task = db.get(InspectionTask, finding.task_id)
    item = db.get(ChecklistItem, finding.item_id)
    assignee = db.get(User, task.assigned_user_id) if task else None

    result = db.scalar(
        select(InspectionResult).where(
            InspectionResult.task_id == finding.task_id, InspectionResult.item_id == finding.item_id
        )
    )
    photos = db.scalars(
        select(InspectionPhoto).where(
            InspectionPhoto.task_id == finding.task_id, InspectionPhoto.item_id == finding.item_id
        )
    ).all()

    resolutions = db.scalars(
        select(FindingResolution)
        .where(FindingResolution.finding_id == finding.id)
        .order_by(FindingResolution.created_at.asc())
    ).all()

    return FindingDetailOut(
        id=finding.id,
        severity=finding.severity,
        description=finding.description,
        status=finding.status,
        created_at=finding.created_at,
        closed_at=finding.closed_at,
        asset_node_id=finding.asset_node_id,
        asset_path_label=_asset_path_label(db, finding.asset_node_id),
        item_id=finding.item_id,
        item_label=item.label if item else "-",
        item_unit=item.unit if item else None,
        result=(
            FindingResultContext(
                value_text=result.value_text,
                value_number=float(result.value_number) if result.value_number is not None else None,
                value_bool=result.value_bool,
                note=result.note,
            )
            if result
            else None
        ),
        # TODO: ganti dengan presigned GET URL (lihat pola presigned PUT di
        # app/api/v1/sync_uploads.py) -- saat ini object_key dikembalikan mentah,
        # sama seperti endpoint GET /tasks/{id} yang sudah ada.
        photo_urls=[p.object_key for p in photos],
        task=FindingTaskContext(
            id=task.id,
            due_date=str(task.due_date),
            submitted_at=task.submitted_at,
            assigned_user_id=task.assigned_user_id,
            assigned_user_name=assignee.full_name if assignee else "-",
            general_condition=task.general_condition,
            findings_note=task.findings_note,
            temporary_action=task.temporary_action,
        ) if task else None,
        resolutions=[_resolution_out(db, r) for r in resolutions],
    )


@router.patch("/{finding_id}", response_model=FindingOut)
def update_finding(
    finding_id: uuid.UUID,
    payload: FindingUpdate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
):
    """
    Transisi status manual sederhana (mis. sekadar acknowledge tanpa alur solusi
    formal). Untuk alur "supervisor mengajukan solusi -> atasan memberi feedback",
    gunakan POST /findings/{id}/resolutions dan POST /findings/resolutions/{id}/feedback
    di bawah -- endpoint tsb yang mengelola transisi ke 'solution_proposed'/'closed'.
    """
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding tidak ditemukan")
    enforce_plant_scope(current_user, finding.plant_id)
    finding.status = payload.status
    if payload.status.value == "closed":
        finding.closed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(finding)
    return finding


@router.post("/{finding_id}/resolutions", response_model=FindingResolutionOut, status_code=status.HTTP_201_CREATED)
def propose_resolution(
    finding_id: uuid.UUID,
    payload: FindingResolutionCreate,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.supervisor))],
):
    """
    Supervisor mengajukan usulan solusi/tindakan atas suatu finding. Finding
    berpindah ke status 'solution_proposed' dan menunggu feedback dari atasan
    supervisor tsb (User.supervisor_id -> planner_manager, lihat app/models/plant.py).
    """
    finding = db.get(Finding, finding_id)
    if not finding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding tidak ditemukan")
    enforce_plant_scope(current_user, finding.plant_id)

    if finding.status not in (FindingStatus.open, FindingStatus.acknowledged):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Finding berstatus '{finding.status.value}' tidak bisa diajukan solusi baru saat ini",
        )

    boss = db.get(User, current_user.id)
    if not boss or boss.supervisor_id is None:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Akun Anda belum memiliki atasan (Planner/Manager) terdaftar -- lengkapi di Admin > Manajemen User "
            "sebelum bisa mengajukan solusi (feedback butuh penerima yang jelas).",
        )

    resolution = FindingResolution(
        plant_id=finding.plant_id,
        finding_id=finding.id,
        proposed_by=current_user.id,
        proposed_solution=payload.proposed_solution,
        decision=FindingResolutionDecision.pending_feedback,
    )
    db.add(resolution)
    finding.status = FindingStatus.solution_proposed
    db.commit()
    db.refresh(resolution)
    return _resolution_out(db, resolution)


@router.get("/resolutions/inbox", response_model=list[FindingResolutionOut])
def my_feedback_inbox(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    """
    Daftar usulan solusi yang menunggu feedback dari planner/manager ini secara
    spesifik -- yaitu usulan yang diajukan oleh supervisor yang menjadi bawahan
    langsungnya (User.supervisor_id == current_user.id), selaras dengan pembatasan
    antrean approval berbasis hierarki di app/api/v1/reports.py.
    """
    stmt = (
        select(FindingResolution)
        .join(User, User.id == FindingResolution.proposed_by)
        .where(FindingResolution.decision == FindingResolutionDecision.pending_feedback, User.supervisor_id == current_user.id)
    )
    if current_user.plant_id is not None:
        stmt = stmt.where(FindingResolution.plant_id == current_user.plant_id)
    resolutions = db.scalars(stmt.order_by(FindingResolution.created_at.asc())).all()
    return [_resolution_out(db, r) for r in resolutions]


@router.post("/resolutions/{resolution_id}/feedback", response_model=FindingResolutionOut)
def give_feedback(
    resolution_id: uuid.UUID,
    payload: FindingResolutionFeedback,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    """
    Atasan (planner_manager) memberi feedback atas usulan solusi supervisor:
    - approved         -> finding otomatis ditutup (closed).
    - needs_revision    -> finding kembali ke 'acknowledged' supaya supervisor bisa
                           mengajukan usulan baru (putaran berikutnya, riwayat lama tetap ada).
    Hanya atasan LANGSUNG dari supervisor yang mengajukan yang boleh memberi feedback
    (bukan sembarang planner_manager lain), konsisten dengan struktur organisasi.
    """
    if payload.decision not in (FindingResolutionDecision.approved, FindingResolutionDecision.needs_revision):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "decision harus 'approved' atau 'needs_revision'")

    resolution = db.get(FindingResolution, resolution_id)
    if not resolution:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usulan solusi tidak ditemukan")
    enforce_plant_scope(current_user, resolution.plant_id)

    if resolution.decision != FindingResolutionDecision.pending_feedback:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Usulan ini sudah pernah diberi feedback")

    proposer = db.get(User, resolution.proposed_by)
    if not proposer or proposer.supervisor_id != current_user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Anda bukan atasan langsung dari supervisor yang mengajukan usulan ini",
        )

    finding = db.get(Finding, resolution.finding_id)
    if not finding:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Finding terkait tidak ditemukan")

    resolution.decision = payload.decision
    resolution.reviewed_by = current_user.id
    resolution.reviewed_at = datetime.now(timezone.utc)
    resolution.feedback_note = payload.feedback_note

    if payload.decision == FindingResolutionDecision.approved:
        finding.status = FindingStatus.closed
        finding.closed_at = datetime.now(timezone.utc)
    else:
        finding.status = FindingStatus.acknowledged

    db.commit()
    db.refresh(resolution)
    return _resolution_out(db, resolution)
