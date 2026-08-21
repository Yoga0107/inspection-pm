"""add specification_spare_part to asset_level - hierarki 6 level equipment tree

Sebelumnya asset_level hanya 5 level (system, sub_system, equipment, sub_equipment,
spare_part). Field data lapangan menunjukkan ada level tambahan di antara
sub_equipment dan spare_part, yaitu "Specification/Spare Part" -- pengelompokan
spare part berdasarkan spesifikasi/kategori sebelum item spare part itu sendiri.
Contoh: Sub_Equipment "Motor" -> Specification_Spare_Part (kategori) -> Spare_Part
"TELEMECANIQUE BREAKER GV3-P40".

Revision ID: 0006_asset_level_spec_spare_part
Revises: 0005_user_supervisor_hierarchy
Create Date: 2026-08-20
"""
from alembic import op

revision = "0007_asset_level_spec_spare_part"
down_revision = "0006_user_supervisor_hierarchy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Ditambahkan SEBELUM 'spare_part' agar urutan enum tetap mencerminkan urutan
    # hierarki (meski PostgreSQL tidak menjadikan urutan enum sebagai constraint --
    # urutan hierarki sesungguhnya ditegakkan di application layer, lihat
    # app/models/asset.py ASSET_LEVEL_ORDER & app/api/v1/assets.py create_asset).
    op.execute("ALTER TYPE asset_level ADD VALUE IF NOT EXISTS 'specification_spare_part' BEFORE 'spare_part'")


def downgrade() -> None:
    # PostgreSQL tidak mendukung DROP VALUE dari enum secara langsung. Pastikan tidak
    # ada asset_nodes berlevel 'specification_spare_part' sebelum downgrade manual.
    pass
