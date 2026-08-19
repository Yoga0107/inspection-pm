import uuid
from datetime import date, datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Header, status
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_scoped_db, require_roles, enforce_plant_scope
from app.models.plant import UserRole
from app.models.task import InspectionTask, InspectionResult, InspectionPhoto, TaskStatus, ApprovalDecision
from app.models.checklist import ChecklistItem, ChecklistItemThreshold, InputType
from app.models.finding import Finding, FindingStatus
from app.models.audit import AuditAction
from app.schemas.task import (
    TaskOut, TaskDetailOut, DraftUpdateRequest, SubmitRequest, ApprovalRequest,
    TaskBundleOut, TaskBundleItem, TaskResultsOut, ResultAnswerOut,
)
from app.services.audit import write_audit_log
from app.services.threshold import evaluate_numeric, evaluate_boolean, maybe_create_finding
from app.services.notification import notify_super_critical_finding

router = APIRouter(prefix="/tasks", tags=["tasks"])

# In-memory idempotency cache sederhana (produksi: pindahkan ke Redis, lihat NFR §10).
_IDEMPOTENCY_CACHE: dict[str, uuid.UUID] = {}


@router.get("", response_model=list[TaskOut])
def list_tasks(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician, UserRole.supervisor, UserRole.planner_manager))],
    date_: str = "today",
    status_: str | None = None,
    shift: str | None = None,
):
    stmt = select(InspectionTask)
    if date_ == "today":
        stmt = stmt.where(InspectionTask.due_date == date.today())
    if status_:
        stmt = stmt.where(InspectionTask.status == status_)
    if shift:
        stmt = stmt.where(InspectionTask.shift == shift)

    if current_user.role == UserRole.technician:
        stmt = stmt.where(InspectionTask.assigned_user_id == current_user.id)
    elif current_user.role == UserRole.supervisor:
        stmt = stmt.where(InspectionTask.supervisor_id == current_user.id)
    elif current_user.role == UserRole.planner_manager:
        stmt = stmt.where(InspectionTask.planner_id == current_user.id)

    return db.scalars(stmt).all()


@router.get("/bundle", response_model=TaskBundleOut)
def get_bundle(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician))],
):
    """
    PRD §4.7.6: satu panggilan mengembalikan task + template + item + threshold
    untuk pre-cache pagi hari sebelum teknisi masuk area blank-spot.
    """
    tasks = db.scalars(
        select(InspectionTask).where(
            InspectionTask.due_date == date.today(),
            InspectionTask.assigned_user_id == current_user.id,
        )
    ).all()

    items_out = []
    for task in tasks:
        items = db.scalars(
            select(ChecklistItem).where(
                ChecklistItem.template_id == task.template_id, ChecklistItem.deleted_at.is_(None)
            )
        ).all()
        item_ids = [i.id for i in items]
        thresholds = db.scalars(
            select(ChecklistItemThreshold).where(
                ChecklistItemThreshold.item_id.in_(item_ids), ChecklistItemThreshold.deleted_at.is_(None)
            )
        ).all() if item_ids else []

        items_out.append(TaskBundleItem(
            task=TaskOut.model_validate(task),
            template_id=task.template_id,
            checklist_items=[
                {"id": str(i.id), "seq": i.seq, "label": i.label, "input_type": i.input_type.value,
                 "unit": i.unit, "options": i.options, "is_required": i.is_required}
                for i in items
            ],
            thresholds=[
                {"id": str(t.id), "item_id": str(t.item_id), "band": t.band.value, "operator": t.operator.value,
                 "min_value": float(t.min_value) if t.min_value is not None else None,
                 "max_value": float(t.max_value) if t.max_value is not None else None,
                 "boolean_expected_value": t.boolean_expected_value}
                for t in thresholds
            ],
        ))

    return TaskBundleOut(tasks=items_out)


@router.get("/{task_id}", response_model=TaskDetailOut)
def get_task(
    task_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician, UserRole.supervisor, UserRole.planner_manager))],
):
    task = db.get(InspectionTask, task_id)
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    enforce_plant_scope(current_user, task.plant_id)
    return task


@router.get("/{task_id}/results", response_model=TaskResultsOut)
def get_task_results(
    task_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician, UserRole.supervisor, UserRole.planner_manager))],
):
    """
    Detail lengkap hasil pengisian checklist suatu task -- dipakai approver
    (Supervisor/Planner) untuk melihat pekerjaan teknisi sebelum approve/reject,
    dan juga oleh teknisi untuk melihat kembali laporan yang sudah disubmit.
    """
    task = db.get(InspectionTask, task_id)
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    enforce_plant_scope(current_user, task.plant_id)
    if current_user.role == UserRole.technician and task.assigned_user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")

    results = db.scalars(select(InspectionResult).where(InspectionResult.task_id == task.id)).all()
    items_by_id = {
        i.id: i for i in db.scalars(
            select(ChecklistItem).where(ChecklistItem.template_id == task.template_id)
        ).all()
    }
    photos = db.scalars(select(InspectionPhoto).where(InspectionPhoto.task_id == task.id)).all()

    answers = [
        ResultAnswerOut(
            item_id=r.item_id,
            label=items_by_id[r.item_id].label if r.item_id in items_by_id else "(item terhapus)",
            input_type=items_by_id[r.item_id].input_type.value if r.item_id in items_by_id else "text",
            unit=items_by_id[r.item_id].unit if r.item_id in items_by_id else None,
            value_text=r.value_text,
            value_number=float(r.value_number) if r.value_number is not None else None,
            value_bool=r.value_bool,
            band=r.band.value if r.band else None,
            note=r.note,
        )
        for r in results
    ]

    return TaskResultsOut(
        task=TaskOut.model_validate(task),
        general_condition=task.general_condition,
        findings_note=task.findings_note,
        temporary_action=task.temporary_action,
        answers=answers,
        photos=[{"id": str(p.id), "object_key": p.object_key, "caption": p.caption} for p in photos],
    )


@router.patch("/{task_id}/start", response_model=TaskOut)
def start_task(
    task_id: uuid.UUID,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician))],
):
    task = db.get(InspectionTask, task_id)
    if not task or task.assigned_user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    if task.status != TaskStatus.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, "Task sudah tidak dalam status pending")
    task.status = TaskStatus.in_progress
    task.started_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(task)
    return task


@router.put("/{task_id}/draft", response_model=TaskOut)
def save_draft(
    task_id: uuid.UUID,
    payload: DraftUpdateRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician))],
):
    """Idempotent -- aman dipanggil berulang saat sync offline (PRD §9, §4.7.4)."""
    task = db.get(InspectionTask, task_id)
    if not task or task.assigned_user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    if task.status not in (TaskStatus.pending, TaskStatus.in_progress, TaskStatus.rejected):
        # Begitu status sudah lewat submitted (dan belum ditolak), draft offline yang telat
        # dianggap invalid (PRD §4.7.4). Status 'rejected' TETAP boleh diedit -- itu alur revisi.
        raise HTTPException(status.HTTP_409_CONFLICT, "Task sudah disubmit, draft tidak bisa diubah lagi")
    task.draft_state = payload.form_state
    db.commit()
    db.refresh(task)
    return task


@router.post("/{task_id}/submit", response_model=TaskOut)
def submit_task(
    task_id: uuid.UUID,
    payload: SubmitRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.technician))],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    if idempotency_key and idempotency_key in _IDEMPOTENCY_CACHE:
        cached_id = _IDEMPOTENCY_CACHE[idempotency_key]
        return db.get(InspectionTask, cached_id)

    task = db.get(InspectionTask, task_id)
    if not task or task.assigned_user_id != current_user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    if task.status not in (TaskStatus.pending, TaskStatus.in_progress, TaskStatus.rejected):
        raise HTTPException(status.HTTP_409_CONFLICT, "Task sudah disubmit sebelumnya")

    is_revision = task.status == TaskStatus.rejected
    if is_revision:
        # Alur revisi (PRD §3): task yang ditolak Supervisor/Planner kembali ke teknisi
        # untuk direvisi & disubmit ulang. Bersihkan hasil & finding open dari submission
        # sebelumnya supaya tidak menumpuk data duplikat, lalu reset keputusan approval
        # supaya alur review dimulai ulang dari Supervisor.
        db.execute(delete(InspectionResult).where(InspectionResult.task_id == task.id))
        db.execute(delete(Finding).where(Finding.task_id == task.id, Finding.status == FindingStatus.open))
        task.supervisor_id = None
        task.supervisor_decision = None
        task.supervisor_decided_at = None
        task.supervisor_note = None
        task.planner_id = None
        task.planner_decision = None
        task.planner_decided_at = None
        task.planner_note = None

    items_by_id = {
        i.id: i for i in db.scalars(
            select(ChecklistItem).where(ChecklistItem.template_id == task.template_id)
        ).all()
    }

    super_critical_found = False
    super_critical_item_label = None
    for ans in payload.answers:
        item = items_by_id.get(ans.item_id)
        if not item:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, f"item_id {ans.item_id} tidak sesuai template task ini")

        thresholds = db.scalars(
            select(ChecklistItemThreshold).where(
                ChecklistItemThreshold.item_id == ans.item_id, ChecklistItemThreshold.deleted_at.is_(None)
            )
        ).all()

        band = None
        if item.input_type == InputType.numeric and ans.value_number is not None:
            band = evaluate_numeric(float(ans.value_number), thresholds)
        elif item.input_type == InputType.boolean and ans.value_bool is not None:
            band = evaluate_boolean(ans.value_bool, thresholds)

        result = InspectionResult(
            plant_id=task.plant_id, task_id=task.id, item_id=ans.item_id,
            value_text=ans.value_text, value_number=ans.value_number, value_bool=ans.value_bool,
            band=band, note=ans.note,
        )
        db.add(result)

        if band is not None and band.value != "normal":
            finding = maybe_create_finding(
                db, plant_id=task.plant_id, task_id=task.id, asset_node_id=task.asset_node_id,
                item_id=ans.item_id, band=band, description=ans.note or item.label,
            )
            if finding and band.value == "super_critical":
                super_critical_found = True
                super_critical_item_label = item.label

    task.status = TaskStatus.submitted
    task.submitted_at = datetime.now(timezone.utc)
    task.draft_state = None
    task.general_condition = payload.general_condition
    task.findings_note = payload.findings_note
    task.temporary_action = payload.temporary_action

    write_audit_log(db, actor_id=current_user.id, plant_id=task.plant_id, entity="inspection_tasks",
                     entity_id=task.id, action=AuditAction.update,
                     diff={"action": "resubmit_after_reject" if is_revision else "submit"})

    db.flush()

    if super_critical_found:
        # PRD §4.5: Super Critical -> notifikasi push ke Supervisor & Planner/Manager bersamaan.
        notify_super_critical_finding(
            db, plant_id=task.plant_id, task_id=task.id, asset_node_id=task.asset_node_id,
            item_label=super_critical_item_label or "Item inspeksi",
        )

    db.commit()
    db.refresh(task)

    if idempotency_key:
        _IDEMPOTENCY_CACHE[idempotency_key] = task.id

    return task


def _decide(
    task: InspectionTask, decision: ApprovalDecision, note: str | None,
    *, level: str, actor_id: uuid.UUID, db: Session,
) -> InspectionTask:
    now = datetime.now(timezone.utc)
    if level == "supervisor":
        task.supervisor_id = actor_id
        task.supervisor_decision = decision
        task.supervisor_decided_at = now
        task.supervisor_note = note
        task.status = TaskStatus.supervisor_approved if decision == ApprovalDecision.approved else TaskStatus.rejected
    else:
        task.planner_id = actor_id
        task.planner_decision = decision
        task.planner_decided_at = now
        task.planner_note = note
        task.status = TaskStatus.planner_approved if decision == ApprovalDecision.approved else TaskStatus.rejected

    write_audit_log(
        db, actor_id=actor_id, plant_id=task.plant_id, entity="inspection_tasks", entity_id=task.id,
        action=AuditAction.approve if decision == ApprovalDecision.approved else AuditAction.reject,
        diff={"level": level, "note": note},
    )
    return task


@router.patch("/{task_id}/approve/supervisor", response_model=TaskOut)
def approve_supervisor(
    task_id: uuid.UUID,
    payload: ApprovalRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.supervisor))],
):
    task = db.get(InspectionTask, task_id)
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    enforce_plant_scope(current_user, task.plant_id)
    if task.status != TaskStatus.submitted:
        raise HTTPException(status.HTTP_409_CONFLICT, "Task belum berstatus submitted")
    task = _decide(task, payload.decision, payload.note, level="supervisor", actor_id=current_user.id, db=db)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/{task_id}/approve/planner", response_model=TaskOut)
def approve_planner(
    task_id: uuid.UUID,
    payload: ApprovalRequest,
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    task = db.get(InspectionTask, task_id)
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task tidak ditemukan")
    if task.status != TaskStatus.supervisor_approved:
        raise HTTPException(status.HTTP_409_CONFLICT, "Task belum disetujui Supervisor")
    task = _decide(task, payload.decision, payload.note, level="planner", actor_id=current_user.id, db=db)
    db.commit()
    db.refresh(task)
    return task