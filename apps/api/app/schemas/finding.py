import uuid
from datetime import datetime
from pydantic import BaseModel

from app.models.finding import FindingSeverity, FindingStatus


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
