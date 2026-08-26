"""merge asset_level & supervisor_hierarchy heads (final)

Migration 9eed94c7fef6 menggabungkan 0005_asset_level_spec_spare_part dan
0006_user_supervisor_hierarchy -- TAPI bukan 0007_asset_level_spec_spare_part
(ujung asli cabang 0006). Akibatnya ada 2 head yang masih berdiri sendiri:
- 0007_asset_level_spec_spare_part
- 9eed94c7fef6

Migration ini murni menyatukan keduanya menjadi satu head, tidak mengubah
data/skema apa pun (upgrade/downgrade kosong). Setelah ini, `alembic upgrade
head` (tunggal) akan berjalan normal lagi.

Revision ID: 0008_merge_asset_supervisor_heads
Revises: 0007_asset_level_spec_spare_part, 9eed94c7fef6
Create Date: 2026-08-26
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_merge_asset_super_heads"
down_revision = ("0007_asset_level_spec_spare_part", "9eed94c7fef6")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
