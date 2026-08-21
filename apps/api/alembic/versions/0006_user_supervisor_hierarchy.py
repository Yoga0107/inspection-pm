"""add users.supervisor_id - struktur atasan (technician -> supervisor -> planner_manager)

Sebelumnya tidak ada relasi organisasi antar user, sehingga antrean approval
menampilkan SEMUA task berstatus submitted/supervisor_approved di plant tsb ke
SEMUA supervisor/planner, bukan hanya bawahan mereka sendiri. Kolom ini dipakai
app/api/v1/reports.py (approval_queue) untuk membatasi antrean approval sesuai
struktur organisasi masing-masing (lihat juga app/api/v1/users.py _validate_role_plant).

Revision ID: 0005_user_supervisor_hierarchy
Revises: 0004_task_narrative_fields
Create Date: 2026-08-20
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0006_user_supervisor_hierarchy"
down_revision = "0004_task_narrative_fields"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("supervisor_id", pg.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_users_supervisor_id_users", "users", "users", ["supervisor_id"], ["id"]
    )
    op.create_index("ix_users_supervisor_id", "users", ["supervisor_id"])


def downgrade() -> None:
    op.drop_index("ix_users_supervisor_id", table_name="users")
    op.drop_constraint("fk_users_supervisor_id_users", "users", type_="foreignkey")
    op.drop_column("users", "supervisor_id")
