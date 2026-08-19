import uuid
import enum

from sqlalchemy import String, Integer, Boolean, ForeignKey, Enum as SAEnum, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin


class InputType(str, enum.Enum):
    boolean = "boolean"
    numeric = "numeric"
    dropdown = "dropdown"
    text = "text"
    photo = "photo"


class ThresholdBand(str, enum.Enum):
    normal = "normal"
    critical = "critical"
    super_critical = "super_critical"


class ThresholdOperator(str, enum.Enum):
    between = "between"
    gt = "gt"
    gte = "gte"
    lt = "lt"
    lte = "lte"
    eq = "eq"


class ChecklistTemplate(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin, Base):
    __tablename__ = "checklist_templates"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    applies_to_level: Mapped[str] = mapped_column(String(32), nullable=False)
    asset_type: Mapped[str] = mapped_column(String(128), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)


class ChecklistItem(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin, Base):
    __tablename__ = "checklist_items"

    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("checklist_templates.id"), nullable=False, index=True
    )
    seq: Mapped[int] = mapped_column(Integer, default=0)
    label: Mapped[str] = mapped_column(String(255), nullable=False)
    input_type: Mapped[InputType] = mapped_column(SAEnum(InputType, name="input_type"), nullable=False)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)  # bebas: mm/s, dB, RPM, °C, dst
    options: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # untuk dropdown
    is_required: Mapped[bool] = mapped_column(Boolean, default=True)


class ChecklistItemThreshold(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin, Base):
    __tablename__ = "checklist_item_thresholds"

    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("checklist_items.id"), nullable=False, index=True
    )
    band: Mapped[ThresholdBand] = mapped_column(SAEnum(ThresholdBand, name="threshold_band"), nullable=False)
    operator: Mapped[ThresholdOperator] = mapped_column(
        SAEnum(ThresholdOperator, name="threshold_operator"), nullable=False
    )
    min_value: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    max_value: Mapped[float | None] = mapped_column(Numeric, nullable=True)
    boolean_expected_value: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
