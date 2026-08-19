import uuid
import enum

from sqlalchemy import String, ForeignKey, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.models.mixins import UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin


class AssetLevel(str, enum.Enum):
    system = "system"
    sub_system = "sub_system"
    equipment = "equipment"
    sub_equipment = "sub_equipment"
    spare_part = "spare_part"


class AssetNode(UUIDPKMixin, TimestampMixin, SoftDeleteMixin, PlantScopedMixin, Base):
    """
    Equipment Tree — hierarki 5 level (PRD §4.2).
    `path` disimpan sebagai string materialized path (mis. "root.child.grandchild")
    -- di Postgres gunakan tipe kolom `ltree` (lihat migrasi 0001) untuk query subtree cepat.
    """
    __tablename__ = "asset_nodes"

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("asset_nodes.id"), nullable=True, index=True
    )
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    level: Mapped[AssetLevel] = mapped_column(SAEnum(AssetLevel, name="asset_level"), nullable=False)
    path: Mapped[str] = mapped_column(String(1000), nullable=False, index=True)  # ltree di DB
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str | None] = mapped_column(String(64), nullable=True)
    node_metadata: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
