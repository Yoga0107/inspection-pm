from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import CurrentUser, get_scoped_db, get_current_user
from app.models.task import InspectionTask, TaskStatus
from app.models.finding import Finding, FindingSeverity

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/daily-summary")
def daily_summary(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    date_: date | None = None,
):
    """PRD §4.6: ringkasan harian Supervisor & Planner/Manager. plant_id otomatis dari sesi user (§13.6)."""
    target_date = date_ or date.today()
    base = select(InspectionTask).where(InspectionTask.due_date == target_date)
    if current_user.plant_id is not None:
        base = base.where(InspectionTask.plant_id == current_user.plant_id)
    tasks = db.scalars(base).all()

    total = len(tasks)
    done = sum(1 for t in tasks if t.status in (TaskStatus.submitted, TaskStatus.supervisor_approved, TaskStatus.planner_approved))
    overdue = sum(1 for t in tasks if t.status == TaskStatus.overdue)

    findings_stmt = select(Finding).join(InspectionTask, InspectionTask.id == Finding.task_id).where(
        InspectionTask.due_date == target_date
    )
    if current_user.plant_id is not None:
        findings_stmt = findings_stmt.where(Finding.plant_id == current_user.plant_id)
    findings = db.scalars(findings_stmt).all()
    critical_count = sum(1 for f in findings if f.severity == FindingSeverity.critical)
    super_critical_count = sum(1 for f in findings if f.severity == FindingSeverity.super_critical)

    pending_supervisor = sum(1 for t in tasks if t.status == TaskStatus.submitted)
    pending_planner = sum(1 for t in tasks if t.status == TaskStatus.supervisor_approved)

    return {
        "date": str(target_date),
        "total_tasks": total,
        "completed_tasks": done,
        "overdue_tasks": overdue,
        "findings_critical": critical_count,
        "findings_super_critical": super_critical_count,
        "pending_supervisor_approval": pending_supervisor,
        "pending_planner_approval": pending_planner,
    }


@router.get("/approval-queue")
def approval_queue(
    db: Annotated[Session, Depends(get_scoped_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
    role: str = "supervisor",
):
    if role == "supervisor":
        stmt = select(InspectionTask).where(InspectionTask.status == TaskStatus.submitted)
    else:
        stmt = select(InspectionTask).where(InspectionTask.status == TaskStatus.supervisor_approved)
    if current_user.plant_id is not None:
        stmt = stmt.where(InspectionTask.plant_id == current_user.plant_id)
    tasks = db.scalars(stmt).all()
    return [
        {"id": str(t.id), "asset_node_id": str(t.asset_node_id), "due_date": str(t.due_date), "status": t.status.value}
        for t in tasks
    ]
