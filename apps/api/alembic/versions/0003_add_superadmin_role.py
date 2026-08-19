"""add superadmin role - satu-satunya role yang boleh mengelola user & plant

Revision ID: 0003_add_superadmin_role
Revises: 0002_push_subscriptions
Create Date: 2026-08-19
"""
from alembic import op

revision = "0003_add_superadmin_role"
down_revision = "0002_push_subscriptions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # PostgreSQL 12+ mengizinkan ALTER TYPE ... ADD VALUE di dalam transaksi, tapi value
    # baru tidak bisa dipakai di query pada transaksi yang sama -- aman di sini karena
    # migration ini hanya menambah value, tidak langsung memakainya.
    op.execute("ALTER TYPE user_role ADD VALUE IF NOT EXISTS 'superadmin'")


def downgrade() -> None:
    # PostgreSQL tidak mendukung DROP VALUE dari enum secara langsung. Downgrade penuh
    # butuh rebuild tipe (buat enum baru tanpa 'superadmin', migrasi kolom, drop enum lama)
    # -- di luar cakupan downgrade sederhana ini. Pastikan tidak ada user berrole
    # 'superadmin' sebelum mencoba downgrade migration ini secara manual.
    pass