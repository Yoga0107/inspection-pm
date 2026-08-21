import uuid
from pydantic import BaseModel

from app.models.checklist import InputType, ThresholdBand, ThresholdOperator


class ChecklistTemplateCreate(BaseModel):
    name: str
    applies_to_level: str
    asset_type: str
    is_active: bool = True


class ChecklistTemplateUpdate(BaseModel):
    name: str | None = None
    applies_to_level: str | None = None
    asset_type: str | None = None
    is_active: bool | None = None
    # Menaikkan version dilakukan manual oleh planner saat perubahan template dianggap
    # signifikan (mis. urutan/isi item berubah drastis) -- lihat PRD §4.2 riwayat versi.
    version: int | None = None


class ChecklistTemplateOut(BaseModel):
    id: uuid.UUID
    name: str
    applies_to_level: str
    asset_type: str
    is_active: bool
    version: int

    model_config = {"from_attributes": True}


class ChecklistItemCreate(BaseModel):
    template_id: uuid.UUID
    seq: int = 0
    label: str
    input_type: InputType
    unit: str | None = None
    options: dict | None = None
    is_required: bool = True


class ChecklistItemUpdate(BaseModel):
    seq: int | None = None
    label: str | None = None
    unit: str | None = None
    options: dict | None = None
    is_required: bool | None = None


class ChecklistItemOut(BaseModel):
    id: uuid.UUID
    template_id: uuid.UUID
    seq: int
    label: str
    input_type: InputType
    unit: str | None
    options: dict | None
    is_required: bool

    model_config = {"from_attributes": True}


class ThresholdIn(BaseModel):
    band: ThresholdBand
    operator: ThresholdOperator
    min_value: float | None = None
    max_value: float | None = None
    boolean_expected_value: bool | None = None


class ThresholdOut(ThresholdIn):
    id: uuid.UUID
    item_id: uuid.UUID

    model_config = {"from_attributes": True}


class ThresholdReplaceRequest(BaseModel):
    thresholds: list[ThresholdIn]
