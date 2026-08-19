import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPKMixin:
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SoftDeleteMixin:
    """
    Soft delete wajib untuk seluruh tabel master data (PRD §4.8).
    Data transaksional inti (tasks, results, findings, photos) TIDAK memakai mixin ini.
    """
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )


class PlantScopedMixin:
    """
    Kolom plant_id wajib di semua tabel plant-scoped (PRD §13.4) untuk mendukung
    RLS policy + query layer filtering (defense-in-depth, lihat PRD §13.5).
    """
    plant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plants.id"), nullable=False, index=True
    )
