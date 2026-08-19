import uuid
import enum
from datetime import datetime, date

from sqlalchemy import String, Date, DateTime, ForeignKey, Enum as SAEnum, Numeric, Boolean, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, PlantScopedMixin
from app.models.checklist import ThresholdBand


class TaskStatus(str, enum.Enum):
    pending = "pending"
    in_progress = "in_progress"
    submitted = "submitted"
    supervisor_approved = "supervisor_approved"
    planner_approved = "planner_approved"
    rejected = "rejected"
    overdue = "overdue"


class ApprovalDecision(str, enum.Enum):
    approved = "approved"
    rejected = "rejected"


class InspectionTask(UUIDPKMixin, TimestampMixin, PlantScopedMixin, Base):
    """
    Data transaksional inti - TIDAK ada soft delete (retensi 3 tahun, PRD §10 & §4.8).
    """
    __tablename__ = "inspection_tasks"

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("inspection_schedules.id"), nullable=False, index=True
    )
    asset_node_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("asset_nodes.id"), nullable=False)
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("checklist_templates.id"), nullable=False
    )
    assigned_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    shift: Mapped[str | None] = mapped_column(String(32), nullable=True)
    priority: Mapped[str | None] = mapped_column(String(32), nullable=True)

    status: Mapped[TaskStatus] = mapped_column(
        SAEnum(TaskStatus, name="task_status"), default=TaskStatus.pending, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Diisi saat submit (SubmitRequest.general_condition/findings_note/temporary_action) --
    # dulu diterima tapi tidak pernah disimpan, membuat approver tidak bisa melihat konteks
    # naratif laporan teknisi selain jawaban checklist per item.
    general_condition: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    temporary_action: Mapped[str | None] = mapped_column(Text, nullable=True)

    supervisor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    supervisor_decision: Mapped[ApprovalDecision | None] = mapped_column(
        SAEnum(ApprovalDecision, name="approval_decision"), nullable=True
    )
    supervisor_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    supervisor_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    planner_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True)
    planner_decision: Mapped[ApprovalDecision | None] = mapped_column(
        SAEnum(ApprovalDecision, name="approval_decision_planner"), nullable=True
    )
    planner_decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    planner_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    # draft form_state disimpan sebagai JSON mentah sebelum submit (mendukung sync offline §4.7)
    draft_state: Mapped[dict | None] = mapped_column(JSONB, nullable=True)


class InspectionResult(UUIDPKMixin, TimestampMixin, PlantScopedMixin, Base):
    __tablename__ = "inspection_results"

    task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inspection_tasks.id"), nullable=False, index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("checklist_items.id"), nullable=False)
    value_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_number: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    value_bool: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    band: Mapped[ThresholdBand | None] = mapped_column(SAEnum(ThresholdBand, name="result_band"), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class InspectionPhoto(UUIDPKMixin, TimestampMixin, PlantScopedMixin, Base):
    __tablename__ = "inspection_photos"

    task_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inspection_tasks.id"), nullable=False, index=True)
    item_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("checklist_items.id"), nullable=True)
    object_key: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[str | None] = mapped_column(String(255), nullable=True)