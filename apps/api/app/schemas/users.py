import uuid
from pydantic import BaseModel, EmailStr

from app.models.plant import UserRole


class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: UserRole
    plant_id: uuid.UUID | None = None  # None = corporate, hanya valid untuk planner_manager/superadmin
    supervisor_id: uuid.UUID | None = None  # atasan langsung -- lihat app/models/plant.py User.supervisor_id


class UserUpdate(BaseModel):
    full_name: str | None = None
    role: UserRole | None = None
    plant_id: uuid.UUID | None = None
    supervisor_id: uuid.UUID | None = None
    is_active: bool | None = None


class UserResetPassword(BaseModel):
    new_password: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: UserRole
    plant_id: uuid.UUID | None
    supervisor_id: uuid.UUID | None
    is_active: bool

    model_config = {"from_attributes": True}