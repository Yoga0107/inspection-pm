"""add general_condition/findings_note/temporary_action to inspection_tasks

Field ini dulu diterima di payload submit tapi tidak pernah disimpan -- approver
(supervisor/planner) tidak punya cara melihat konteks naratif laporan teknisi.

Revision ID: 0004_task_narrative_fields
Revises: 0003_add_superadmin_role
Create Date: 2026-08-19
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_task_narrative_fields"
down_revision = "0003_add_superadmin_role"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inspection_tasks", sa.Column("general_condition", sa.Text(), nullable=True))
    op.add_column("inspection_tasks", sa.Column("findings_note", sa.Text(), nullable=True))
    op.add_column("inspection_tasks", sa.Column("temporary_action", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("inspection_tasks", "temporary_action")
    op.drop_column("inspection_tasks", "findings_note")
    op.drop_column("inspection_tasks", "general_condition")