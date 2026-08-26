import uuid
from datetime import datetime
from pydantic import BaseModel

from app.models.finding import FindingSeverity, FindingStatus, FindingResolutionDecision


class FindingOut(BaseModel):
    id: uuid.UUID
    task_id: uuid.UUID
    asset_node_id: uuid.UUID
    item_id: uuid.UUID
    severity: FindingSeverity
    description: str | None
    status: FindingStatus
    created_at: datetime
    closed_at: datetime | None

    model_config = {"from_attributes": True}


class FindingUpdate(BaseModel):
    status: FindingStatus


class FindingResolutionOut(BaseModel):
    id: uuid.UUID
    finding_id: uuid.UUID
    proposed_by: uuid.UUID
    proposed_by_name: str
    proposed_solution: str
    decision: FindingResolutionDecision
    reviewed_by: uuid.UUID | None
    reviewed_by_name: str | None
    reviewed_at: datetime | None
    feedback_note: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class FindingResolutionCreate(BaseModel):
    proposed_solution: str


class FindingResolutionFeedback(BaseModel):
    # approved -> finding otomatis ditutup (closed).
    # needs_revision -> finding kembali ke status 'acknowledged' supaya supervisor
    # bisa mengajukan usulan solusi baru (putaran berikutnya).
    decision: FindingResolutionDecision
    feedback_note: str | None = None


class FindingResultContext(BaseModel):
    """Nilai hasil pengukuran/checklist item yang memicu finding ini (PRD §4.5)."""
    value_text: str | None
    value_number: float | None
    value_bool: bool | None
    note: str | None


class FindingTaskContext(BaseModel):
    """Konteks laporan inspeksi tempat finding ini berasal (PRD §4.6 narrative fields)."""
    id: uuid.UUID
    due_date: str
    submitted_at: datetime | None
    assigned_user_id: uuid.UUID
    assigned_user_name: str
    general_condition: str | None
    findings_note: str | None
    temporary_action: str | None


class FindingDetailOut(BaseModel):
    """
    Detail lengkap satu finding/abnormality untuk halaman detail (bukan sekadar
    baris ringkas di list) -- mencakup jalur equipment, label item checklist,
    nilai yang memicu, narasi laporan teknisi, foto, dan riwayat pengajuan solusi.
    """
    id: uuid.UUID
    severity: FindingSeverity
    description: str | None
    status: FindingStatus
    created_at: datetime
    closed_at: datetime | None

    asset_node_id: uuid.UUID
    asset_path_label: str  # mis. "INTAKE / FINE INTAKE / Blower Fan - BF 111 / Motor"
    item_id: uuid.UUID
    item_label: str
    item_unit: str | None

    result: FindingResultContext | None
    photo_urls: list[str]
    task: FindingTaskContext

    resolutions: list[FindingResolutionOut]

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: uuid.UUID
    plant_id: uuid.UUID | None
    actor_id: uuid.UUID
    entity: str
    entity_id: uuid.UUID
    action: str
    diff: dict | None
    created_at: datetime

    model_config = {"from_attributes": True}
