"""merge migration heads

Revision ID: 9eed94c7fef6
Revises: 0005_asset_level_spec_spare_part, 0006_user_supervisor_hierarchy
Create Date: 2026-08-20 14:34:45.250932

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '9eed94c7fef6'
down_revision = ('0005_asset_level_spec_spare_part', '0006_user_supervisor_hierarchy')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
