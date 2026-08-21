"""add specification_spare_part level to asset_level enum (dukung hierarki 6 level:
System -> Sub System -> Equipment -> Sub Equipment -> Specification/Spare Part -> Spare Part)

Revision ID: 0005_asset_level_spec_spare_part
Revises: 0004_task_narrative_fields
Create Date: 2026-08-19
"""
from alembic import op

revision = "0005_asset_level_spec_spare_part"
down_revision = "0004_task_narrative_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE asset_level ADD VALUE IF NOT EXISTS 'specification_spare_part'")


def downgrade() -> None:
    # Postgres tidak mendukung DROP VALUE dari enum secara langsung -- lihat catatan
    # yang sama di 0003_add_superadmin_role.py.
    pass