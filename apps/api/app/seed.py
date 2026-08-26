"""
Seed data awal untuk development/demo (bukan bagian dari migration Alembic).
Jalankan setelah `alembic upgrade head`:

    python -m app.seed

Membuat:
- 2 plant: PLANT-A, PLANT-B
- 1 superadmin (corporate, plant_id=None) -- satu-satunya role yang bisa kelola user & plant
- User per role: 1 planner_manager corporate (plant_id=None), dan per plant:
  1 planner_manager plant-level, 1 supervisor, 1 technician
- Struktur organisasi per plant: planner.X -> supervisor.X -> technician.X
  (User.supervisor_id), dipakai untuk membatasi antrean approval per hierarki
- 1 checklist template + 3 checklist item (boolean, numeric, dropdown) + threshold contoh
- 1 equipment tree contoh (System -> Equipment) di PLANT-A

Password semua user seed (kecuali superadmin): "Password123!"
Superadmin: yoga.putra@cpp.co.id / qweqwe123
"""
import uuid

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.plant import Plant, User, UserRole
from app.models.asset import AssetNode, AssetLevel
from app.models.checklist import ChecklistTemplate, ChecklistItem, ChecklistItemThreshold, InputType, ThresholdBand, ThresholdOperator

SEED_PASSWORD = "Password123!"

SUPERADMIN_EMAIL = "yoga.putra@cpp.co.id"
SUPERADMIN_PASSWORD = "qweqwe123"


def run():
    db = SessionLocal()
    try:
        plant_a = Plant(code="PLANT-A", name="Plant A - Jakarta", timezone="Asia/Jakarta")
        plant_b = Plant(code="PLANT-B", name="Plant B - Surabaya", timezone="Asia/Jakarta")
        db.add_all([plant_a, plant_b])
        db.flush()

        users = [
            User(email=SUPERADMIN_EMAIL, password_hash=hash_password(SUPERADMIN_PASSWORD),
                 full_name="Super Admin", role=UserRole.superadmin, plant_id=None),
            User(email="corporate.manager@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Corporate Planner/Manager", role=UserRole.planner_manager, plant_id=None),
            User(email="planner.a@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Planner Plant A", role=UserRole.planner_manager, plant_id=plant_a.id),
            User(email="supervisor.a@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Supervisor Plant A", role=UserRole.supervisor, plant_id=plant_a.id),
            User(email="technician.a@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Teknisi Plant A", role=UserRole.technician, plant_id=plant_a.id),
            User(email="planner.b@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Planner Plant B", role=UserRole.planner_manager, plant_id=plant_b.id),
            User(email="supervisor.b@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Supervisor Plant B", role=UserRole.supervisor, plant_id=plant_b.id),
            User(email="technician.b@example.com", password_hash=hash_password(SEED_PASSWORD),
                 full_name="Teknisi Plant B", role=UserRole.technician, plant_id=plant_b.id),
        ]
        db.add_all(users)
        db.flush()

        # Struktur organisasi (User.supervisor_id): planner_manager -> supervisor -> technician.
        # planner_manager & superadmin tidak punya atasan. Tanpa ini, antrean approval
        # (GET /reports/approval-queue) akan selalu kosong untuk supervisor/planner
        # karena filternya berbasis hierarki, bukan lagi "semua task di plant".
        by_email = {u.email: u for u in users}
        by_email["supervisor.a@example.com"].supervisor_id = by_email["planner.a@example.com"].id
        by_email["technician.a@example.com"].supervisor_id = by_email["supervisor.a@example.com"].id
        by_email["supervisor.b@example.com"].supervisor_id = by_email["planner.b@example.com"].id
        by_email["technician.b@example.com"].supervisor_id = by_email["supervisor.b@example.com"].id
        db.flush()

        # Equipment tree contoh di Plant A: System -> Equipment
        system_node = AssetNode(
            plant_id=plant_a.id, code="SYS-001", name="Boiler System",
            level=AssetLevel.system, path="SYS-001",
        )
        db.add(system_node)
        db.flush()
        equipment_node = AssetNode(
            plant_id=plant_a.id, parent_id=system_node.id, code="EQ-001", name="Boiler Feed Pump",
            level=AssetLevel.equipment, path=f"{system_node.path}.EQ-001",
        )
        db.add(equipment_node)
        db.flush()

        template = ChecklistTemplate(
            plant_id=plant_a.id, name="Inspeksi Harian Pompa", applies_to_level="equipment",
            asset_type="pump", version=1,
        )
        db.add(template)
        db.flush()

        item_bool = ChecklistItem(
            plant_id=plant_a.id, template_id=template.id, seq=1,
            label="Kebocoran oli terlihat?", input_type=InputType.boolean, is_required=True,
        )
        item_numeric = ChecklistItem(
            plant_id=plant_a.id, template_id=template.id, seq=2,
            label="Getaran (vibration)", input_type=InputType.numeric, unit="mm/s", is_required=True,
        )
        item_dropdown = ChecklistItem(
            plant_id=plant_a.id, template_id=template.id, seq=3,
            label="Kondisi umum", input_type=InputType.dropdown,
            options={"choices": ["Baik", "Perlu perhatian", "Rusak"]}, is_required=True,
        )
        db.add_all([item_bool, item_numeric, item_dropdown])
        db.flush()

        db.add_all([
            ChecklistItemThreshold(
                plant_id=plant_a.id, item_id=item_bool.id, band=ThresholdBand.critical,
                operator=ThresholdOperator.eq, boolean_expected_value=False,
            ),
            ChecklistItemThreshold(
                plant_id=plant_a.id, item_id=item_numeric.id, band=ThresholdBand.normal,
                operator=ThresholdOperator.between, min_value=0, max_value=4.5,
            ),
            ChecklistItemThreshold(
                plant_id=plant_a.id, item_id=item_numeric.id, band=ThresholdBand.critical,
                operator=ThresholdOperator.between, min_value=4.5, max_value=7.1,
            ),
            ChecklistItemThreshold(
                plant_id=plant_a.id, item_id=item_numeric.id, band=ThresholdBand.super_critical,
                operator=ThresholdOperator.gt, min_value=7.1,
            ),
        ])

        db.commit()
        print("Seed selesai.")
        for u in users:
            boss = f", atasan={u.supervisor_id}" if u.supervisor_id else ""
            pw = SUPERADMIN_PASSWORD if u.email == SUPERADMIN_EMAIL else SEED_PASSWORD
            print(f"  - {u.email} / {pw} ({u.role.value}, plant={'corporate' if u.plant_id is None else u.plant_id}{boss})")
    finally:
        db.close()


if __name__ == "__main__":
    run()