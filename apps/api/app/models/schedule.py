import uuid

from sqlalchemy import String, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin


class InspectionSchedule(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin, Base):
    __tablename__ = "inspection_schedules"

    asset_node_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("asset_nodes.id"), nullable=False, index=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("checklist_templates.id"), nullable=False
    )
    frequency: Mapped[str] = mapped_column(String(64), nullable=False)  # interval, mis. "daily", "weekly"
    shift: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assigned_role: Mapped[str | None] = mapped_column(String(32), nullable=True)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True
    )
    created_by_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
