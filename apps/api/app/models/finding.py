import uuid
import enum
from datetime import datetime

from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, PlantScopedMixin


class FindingSeverity(str, enum.Enum):
    critical = "critical"
    super_critical = "super_critical"


class FindingStatus(str, enum.Enum):
    open = "open"
    acknowledged = "acknowledged"
    # Supervisor sudah mengajukan usulan solusi (lihat FindingResolution) dan
    # sedang menunggu feedback dari atasannya (planner_manager).
    solution_proposed = "solution_proposed"
    closed = "closed"


class FindingResolutionDecision(str, enum.Enum):
    pending_feedback = "pending_feedback"
    approved = "approved"
    needs_revision = "needs_revision"


class Finding(UUIDPKMixin, TimestampMixin, PlantScopedMixin, Base):
    __tablename__ = "findings"

    task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inspection_tasks.id"), nullable=False, index=True)
    asset_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("asset_nodes.id"), nullable=False)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("checklist_items.id"), nullable=False)
    severity: Mapped[FindingSeverity] = mapped_column(SAEnum(FindingSeverity, name="finding_severity"), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[FindingStatus] = mapped_column(
        SAEnum(FindingStatus, name="finding_status"), default=FindingStatus.open, index=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FindingResolution(UUIDPKMixin, TimestampMixin, PlantScopedMixin, Base):
    """
    Satu baris = satu "putaran" tindak lanjut: supervisor mengajukan usulan solusi,
    lalu atasannya (planner_manager, ditentukan lewat User.supervisor_id milik
    supervisor tsb -- lihat app/api/v1/findings.py) memberi feedback. Kalau atasan
    minta revisi, supervisor mengajukan usulan baru sebagai baris berikutnya --
    sehingga seluruh riwayat diskusi tetap tersimpan (append-only, selaras dengan
    pola audit log yang sudah dipakai di modul lain).
    """
    __tablename__ = "finding_resolutions"

    finding_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("findings.id"), nullable=False, index=True)

    proposed_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    proposed_solution: Mapped[str] = mapped_column(Text, nullable=False)

    decision: Mapped[FindingResolutionDecision] = mapped_column(
        SAEnum(FindingResolutionDecision, name="finding_resolution_decision"),
        default=FindingResolutionDecision.pending_feedback,
        index=True,
    )
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    feedback_note: Mapped[str | None] = mapped_column(Text, nullable=True)
