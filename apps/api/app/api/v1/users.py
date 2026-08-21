import uuid
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import CurrentUser, require_roles
from app.core.security import hash_password
from app.models.plant import User, UserRole, Plant
from app.models.audit import AuditAction
from app.schemas.users import UserCreate, UserUpdate, UserResetPassword, UserOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/users", tags=["users"])

# Hanya superadmin yang boleh mengelola akun user & plant (dipisah dari planner_manager,
# yang mengelola data operasional plant seperti checklist/jadwal/import, bukan akun/akses).
require_superadmin = require_roles(UserRole.superadmin)


def _validate_role_plant(role: UserRole, plant_id: uuid.UUID | None, db: Session) -> None:
    if role == UserRole.superadmin and plant_id is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "superadmin harus corporate-level (plant_id kosong)")
    if role in (UserRole.technician, UserRole.supervisor) and plant_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Role {role.value} wajib memiliki plant_id")
    if plant_id is not None:
        plant = db.get(Plant, plant_id)
        if not plant or plant.deleted_at is not None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "plant_id tidak valid")


def _validate_hierarchy(
    *, user_id: uuid.UUID | None, role: UserRole, plant_id: uuid.UUID | None,
    supervisor_id: uuid.UUID | None, db: Session,
) -> None:
    """
    Struktur organisasi (lihat app/models/plant.py User.supervisor_id):
    technician -> supervisor -> planner_manager. planner_manager & superadmin
    tidak boleh punya atasan. Dipanggil dari create_user & update_user.
    """
    if role in (UserRole.planner_manager, UserRole.superadmin):
        if supervisor_id is not None:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST, f"Role {role.value} tidak memiliki atasan (supervisor_id harus kosong)"
            )
        return

    # technician & supervisor WAJIB punya atasan agar bisa muncul di antrean approval siapa pun.
    if supervisor_id is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Role {role.value} wajib memiliki atasan (supervisor_id)")

    if user_id is not None and supervisor_id == user_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User tidak bisa menjadi atasan dirinya sendiri")

    boss = db.get(User, supervisor_id)
    if not boss or boss.deleted_at is not None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "supervisor_id tidak valid")

    if role == UserRole.technician and boss.role != UserRole.supervisor:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Atasan seorang teknisi harus berrole supervisor")
    if role == UserRole.supervisor and boss.role != UserRole.planner_manager:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Atasan seorang supervisor harus berrole planner_manager")

    # Atasan corporate (plant_id None) boleh membawahi user di plant mana pun; kalau atasan
    # plant-level, harus plant yang sama.
    if boss.plant_id is not None and plant_id is not None and boss.plant_id != plant_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Atasan harus berada di plant yang sama")


@router.get("", response_model=list[UserOut])
def list_users(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
    plant_id: uuid.UUID | None = None,
    role: UserRole | None = None,
):
    stmt = select(User).where(User.deleted_at.is_(None))
    if plant_id:
        stmt = stmt.where(User.plant_id == plant_id)
    if role:
        stmt = stmt.where(User.role == role)
    return db.scalars(stmt.order_by(User.full_name)).all()


@router.get("/technicians", response_model=list[UserOut])
def list_technicians(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager, UserRole.supervisor))],
):
    """
    Daftar teknisi yang boleh dipilih sebagai penerima tugas langsung (mis. saat
    membuat jadwal inspeksi, lihat app/api/v1/schedules.py & ScheduleCreate.assigned_user_id).
    - planner_manager: semua teknisi aktif di plant-nya (atau semua plant kalau corporate).
    - supervisor: hanya teknisi yang menjadi bawahan langsungnya (User.supervisor_id).
    """
    stmt = select(User).where(
        User.deleted_at.is_(None), User.is_active.is_(True), User.role == UserRole.technician
    )
    if current_user.plant_id is not None:
        stmt = stmt.where(User.plant_id == current_user.plant_id)
    if current_user.role == UserRole.supervisor:
        stmt = stmt.where(User.supervisor_id == current_user.id)
    return db.scalars(stmt.order_by(User.full_name)).all()


@router.get("/supervisors", response_model=list[UserOut])
def list_supervisors(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_roles(UserRole.planner_manager))],
):
    """Daftar supervisor bawahan langsung planner/manager ini -- untuk keperluan referensi tim."""
    stmt = select(User).where(
        User.deleted_at.is_(None), User.is_active.is_(True), User.role == UserRole.supervisor,
        User.supervisor_id == current_user.id,
    )
    if current_user.plant_id is not None:
        stmt = stmt.where(User.plant_id == current_user.plant_id)
    return db.scalars(stmt.order_by(User.full_name)).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
):
    _validate_role_plant(payload.role, payload.plant_id, db)
    _validate_hierarchy(
        user_id=None, role=payload.role, plant_id=payload.plant_id,
        supervisor_id=payload.supervisor_id, db=db,
    )

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email sudah terdaftar")

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role=payload.role,
        plant_id=payload.plant_id,
        supervisor_id=payload.supervisor_id,
    )
    db.add(user)
    db.flush()
    write_audit_log(
        db, actor_id=current_user.id, plant_id=payload.plant_id, entity="users", entity_id=user.id,
        action=AuditAction.create,
        diff={"after": {"email": payload.email, "full_name": payload.full_name, "role": payload.role.value,
                         "plant_id": str(payload.plant_id) if payload.plant_id else None}},
    )
    db.commit()
    db.refresh(user)
    return user


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
):
    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User tidak ditemukan")

    new_role = payload.role if payload.role is not None else user.role
    new_plant_id = payload.plant_id if "plant_id" in payload.model_fields_set else user.plant_id
    new_supervisor_id = (
        payload.supervisor_id if "supervisor_id" in payload.model_fields_set else user.supervisor_id
    )
    _validate_role_plant(new_role, new_plant_id, db)
    _validate_hierarchy(
        user_id=user.id, role=new_role, plant_id=new_plant_id, supervisor_id=new_supervisor_id, db=db,
    )

    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(user, field, value)
    db.flush()
    write_audit_log(db, actor_id=current_user.id, plant_id=user.plant_id, entity="users", entity_id=user.id,
                     action=AuditAction.update, diff={"after": {k: str(v) for k, v in changes.items()}})
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(
    user_id: uuid.UUID,
    payload: UserResetPassword,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
):
    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User tidak ditemukan")
    user.password_hash = hash_password(payload.new_password)
    write_audit_log(db, actor_id=current_user.id, plant_id=user.plant_id, entity="users", entity_id=user.id,
                     action=AuditAction.update, diff={"action": "reset_password"})
    db.commit()
    return None


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_user(
    user_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
):
    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User tidak ditemukan")
    if user.id == current_user.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tidak bisa menonaktifkan akun sendiri")
    user.deleted_at = datetime.now(timezone.utc)
    user.deleted_by = current_user.id
    user.is_active = False
    write_audit_log(db, actor_id=current_user.id, plant_id=user.plant_id, entity="users", entity_id=user.id,
                     action=AuditAction.delete)
    db.commit()
    return None


@router.post("/{user_id}/restore", response_model=UserOut)
def restore_user(
    user_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(require_superadmin)],
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User tidak ditemukan")
    user.deleted_at = None
    user.deleted_by = None
    user.is_active = True
    write_audit_log(db, actor_id=current_user.id, plant_id=user.plant_id, entity="users", entity_id=user.id,
                     action=AuditAction.restore)
    db.commit()
    db.refresh(user)
    return user