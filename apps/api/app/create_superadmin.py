"""
Script standalone untuk membuat (atau memastikan ada) satu akun superadmin, AMAN
dijalankan di database yang sudah ada isinya -- tidak menyentuh data lain sama sekali
(berbeda dari app/seed.py yang akan gagal/duplikat kalau plant/user contoh sudah ada).

Kegunaan utama: bootstrap akun superadmin pertama kali setelah migration
0003_add_superadmin_role di-apply ke database yang sudah berjalan sebelumnya (karena
endpoint /users sendiri butuh superadmin yang sudah ada untuk bisa dipakai -- chicken-and-egg
problem untuk instalasi yang sudah punya data).

Jalankan setelah `alembic upgrade head`:

    python -m app.create_superadmin --email admin@example.com --password "GantiSegera123!" --name "Super Admin"

Kalau email sudah terdaftar, script ini akan mem-PROMOTE user tersebut menjadi superadmin
(role diubah, plant_id dikosongkan) alih-alih membuat duplikat.
"""
import argparse

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.plant import User, UserRole


def run(email: str, password: str, full_name: str) -> None:
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            existing.role = UserRole.superadmin
            existing.plant_id = None
            existing.is_active = True
            existing.deleted_at = None
            existing.deleted_by = None
            existing.password_hash = hash_password(password)
            db.commit()
            print(f"User '{email}' sudah ada -> di-promote jadi superadmin dan password direset.")
            return

        user = User(
            email=email,
            password_hash=hash_password(password),
            full_name=full_name,
            role=UserRole.superadmin,
            plant_id=None,
        )
        db.add(user)
        db.commit()
        print(f"Superadmin baru dibuat: {email}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Buat atau promote akun superadmin.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--name", default="Super Admin")
    args = parser.parse_args()
    run(args.email, args.password, args.name)