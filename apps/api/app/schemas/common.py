import uuid
from datetime import datetime
from pydantic import BaseModel

from app.models.asset import AssetLevel


class PlantCreate(BaseModel):
    code: str
    name: str
    timezone: str = "Asia/Jakarta"
    address: str | None = None


class PlantUpdate(BaseModel):
    name: str | None = None
    timezone: str | None = None
    address: str | None = None
    is_active: bool | None = None


class PlantOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    timezone: str
    address: str | None
    is_active: bool

    model_config = {"from_attributes": True}


class AssetNodeCreate(BaseModel):
    parent_id: uuid.UUID | None = None
    code: str
    name: str
    level: AssetLevel
    location: str | None = None
    status: str | None = None
    node_metadata: dict | None = None


class AssetNodeOut(BaseModel):
    id: uuid.UUID
    plant_id: uuid.UUID
    parent_id: uuid.UUID | None
    code: str
    name: str
    level: AssetLevel
    path: str
    location: str | None
    status: str | None

    model_config = {"from_attributes": True}
