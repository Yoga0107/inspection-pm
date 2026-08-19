import calendar
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.plant import Plant, User, UserRole
from app.models.schedule import InspectionSchedule
from app.models.task import InspectionTask, TaskStatus


def _is_due_today(frequency: str, today: date) -> bool:
    """
    PRD §4.4: task inspeksi dibuat otomatis sesuai frequency jadwal.
    Skema saat ini menyimpan frequency sebagai teks bebas ("daily"/"weekly"/"monthly");
    belum ada kolom hari-spesifik (mis. "setiap Senin", "tanggal 5"), jadi dipakai
    konvensi sederhana: weekly = setiap Senin, monthly = tanggal 1. Untuk kontrol lebih
    presisi, tambahkan kolom day_of_week/day_of_month ke inspection_schedules (TODO rilis berikutnya).
    """
    freq = frequency.strip().lower()
    if freq == "daily":
        return True
    if freq == "weekly":
        return today.weekday() == 0  # Senin
    if freq == "monthly":
        return today.day == 1
    # Frequency tidak dikenal -> jangan generate otomatis, biarkan planner buat manual.
    return False


def generate_tasks_for_date(db: Session, *, target_date: date) -> dict:
    """
    Membuat inspection_tasks untuk setiap inspection_schedules aktif yang due
    pada target_date, satu kali per (schedule_id, due_date, assignee) — idempotent,
    aman dipanggil ulang (mis. retry Celery beat) karena mengecek existing dulu.
    """
    created_count = 0
    skipped_no_assignee = []

    plants = db.scalars(select(Plant).where(Plant.is_active.is_(True), Plant.deleted_at.is_(None))).all()

    for plant in plants:
        schedules = db.scalars(
            select(InspectionSchedule).where(
                InspectionSchedule.plant_id == plant.id,
                InspectionSchedule.is_active.is_(True),
                InspectionSchedule.deleted_at.is_(None),
            )
        ).all()

        for schedule in schedules:
            if not _is_due_today(schedule.frequency, target_date):
                continue

            # Tentukan penerima tugas: assigned_user_id eksplisit, atau semua technician
            # aktif dengan assigned_role di plant ini (mis. "technician").
            assignees: list = []
            if schedule.assigned_user_id:
                assignees = [schedule.assigned_user_id]
            elif schedule.assigned_role:
                try:
                    role_enum = UserRole(schedule.assigned_role)
                except ValueError:
                    role_enum = UserRole.technician
                role_users = db.scalars(
                    select(User).where(
                        User.plant_id == plant.id,
                        User.role == role_enum,
                        User.is_active.is_(True),
                        User.deleted_at.is_(None),
                    )
                ).all()
                assignees = [u.id for u in role_users]

            if not assignees:
                skipped_no_assignee.append(str(schedule.id))
                continue

            for user_id in assignees:
                existing = db.scalar(
                    select(InspectionTask).where(
                        InspectionTask.schedule_id == schedule.id,
                        InspectionTask.due_date == target_date,
                        InspectionTask.assigned_user_id == user_id,
                    )
                )
                if existing:
                    continue  # idempotent - sudah pernah dibuat
                task = InspectionTask(
                    plant_id=plant.id,
                    schedule_id=schedule.id,
                    asset_node_id=schedule.asset_node_id,
                    template_id=schedule.template_id,
                    assigned_user_id=user_id,
                    due_date=target_date,
                    shift=schedule.shift,
                    status=TaskStatus.pending,
                )
                db.add(task)
                created_count += 1

    db.commit()
    return {"created": created_count, "schedules_skipped_no_assignee": skipped_no_assignee}


def mark_overdue(db: Session, *, as_of: date) -> int:
    """PRD §4.6: task yang lewat due_date & belum submitted ditandai overdue."""
    tasks = db.scalars(
        select(InspectionTask).where(
            InspectionTask.due_date < as_of,
            InspectionTask.status.in_([TaskStatus.pending, TaskStatus.in_progress]),
        )
    ).all()
    for task in tasks:
        task.status = TaskStatus.overdue
    db.commit()
    return len(tasks)
