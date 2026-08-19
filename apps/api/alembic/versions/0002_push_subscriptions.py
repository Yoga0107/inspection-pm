"""push_subscriptions - web push endpoint per user (untuk notifikasi finding Super Critical)

Revision ID: 0002_push_subscriptions
Revises: 0001_initial
Create Date: 2026-08-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = "0002_push_subscriptions"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "push_subscriptions",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("plant_id", pg.UUID(as_uuid=True), sa.ForeignKey("plants.id"), nullable=False),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("endpoint", sa.String(1000), nullable=False, unique=True),
        sa.Column("p256dh_key", sa.String(255), nullable=False),
        sa.Column("auth_key", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_push_subscriptions_plant_id", "push_subscriptions", ["plant_id"])
    op.create_index("ix_push_subscriptions_user_id", "push_subscriptions", ["user_id"])

    op.execute("ALTER TABLE push_subscriptions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY plant_isolation ON push_subscriptions
        USING (
            plant_id = NULLIF(current_setting('app.current_plant_id', true), '')::uuid
            OR NULLIF(current_setting('app.current_plant_id', true), '') IS NULL
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS push_subscriptions CASCADE")
