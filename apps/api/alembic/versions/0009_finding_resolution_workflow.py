"""finding resolution workflow - supervisor mengajukan solusi, atasan memberi feedback

Sebelumnya Finding.status hanya open -> acknowledged -> closed tanpa jejak
"apa solusinya" dan "siapa yang menyetujui". Migration ini menambahkan:
- Nilai enum baru 'solution_proposed' di finding_status (antara acknowledged & closed).
- Tabel finding_resolutions: riwayat setiap usulan solusi dari supervisor beserta
  feedback dari atasannya (planner_manager). Satu finding bisa punya beberapa
  baris (mis. kalau atasan minta revisi, supervisor mengajukan usulan baru).

Revision ID: 0009_finding_resolution_workflow
Revises: 0008_merge_asset_super_heads
Create Date: 2026-08-26
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0009_finding_resolution_workflow"
down_revision = "0008_merge_asset_super_heads"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TYPE finding_status ADD VALUE IF NOT EXISTS 'solution_proposed' AFTER 'acknowledged'")

    finding_resolution_decision = pg.ENUM(
        "pending_feedback", "approved", "needs_revision",
        name="finding_resolution_decision",
        create_type=False,
    )
    finding_resolution_decision.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "finding_resolutions",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False, index=True),
        sa.Column("finding_id", pg.UUID(as_uuid=True), sa.ForeignKey("findings.id"), nullable=False, index=True),
        sa.Column("proposed_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("proposed_solution", sa.Text(), nullable=False),
        sa.Column(
            "decision", finding_resolution_decision, nullable=False,
            server_default="pending_feedback",
        ),
        sa.Column("reviewed_by", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("feedback_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_finding_resolutions_decision", "finding_resolutions", ["decision"])


def downgrade() -> None:
    op.drop_index("ix_finding_resolutions_decision", table_name="finding_resolutions")
    op.drop_table("finding_resolutions")
    op.execute("DROP TYPE IF EXISTS finding_resolution_decision")
    # PostgreSQL tidak mendukung DROP VALUE dari enum finding_status secara langsung.
    # Pastikan tidak ada findings berstatus 'solution_proposed' sebelum downgrade manual.