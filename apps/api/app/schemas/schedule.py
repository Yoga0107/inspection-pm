import uuid
from pydantic import BaseModel


class ScheduleCreate(BaseModel):
    asset_node_id: uuid.UUID
    template_id: uuid.UUID
    frequency: str
    shift: str | None = None
    assigned_role: str | None = None
    assigned_user_id: uuid.UUID | None = None
    is_active: bool = True


class ScheduleUpdate(BaseModel):
    frequency: str | None = None
    shift: str | None = None
    assigned_role: str | None = None
    assigned_user_id: uuid.UUID | None = None
    is_active: bool | None = None


class ScheduleOut(BaseModel):
    id: uuid.UUID
    asset_node_id: uuid.UUID
    template_id: uuid.UUID
    frequency: str
    shift: str | None
    assigned_role: str | None
    assigned_user_id: uuid.UUID | None
    is_active: bool

    model_config = {"from_attributes": True}
