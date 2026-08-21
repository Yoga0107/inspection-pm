import uuid
import enum

from sqlalchemy import String, Boolean, Enum as SAEnum, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, SoftDeleteMixin


class Plant(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "plants"

    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Jakarta")
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class UserRole(str, enum.Enum):
    technician = "technician"
    supervisor = "supervisor"
    planner_manager = "planner_manager"
    superadmin = "superadmin"


class User(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SAEnum(UserRole, name="user_role"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # NULL = corporate / multi-plant (hanya berlaku untuk planner_manager, lihat PRD §3 & §13)
    plant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("plants.id"), nullable=True, index=True
    )

    # Struktur organisasi (atasan langsung): teknisi -> supervisor -> planner_manager.
    # - technician.supervisor_id merujuk ke seorang user berrole 'supervisor' (atasannya).
    # - supervisor.supervisor_id merujuk ke seorang user berrole 'planner_manager' (atasannya).
    # - planner_manager & superadmin tidak punya atasan (selalu NULL).
    # Dipakai untuk membatasi antrean approval: seorang supervisor hanya melihat submission
    # dari teknisi yang menjadi bawahannya, dan planner/manager hanya melihat task yang sudah
    # disetujui oleh supervisor yang menjadi bawahannya (lihat app/api/v1/reports.py).
    supervisor_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=True, index=True
    )

    @property
    def is_corporate(self) -> bool:
        return self.plant_id is None