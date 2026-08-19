import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.database import get_db, set_local_plant_id
from app.core.security import decode_token
from app.models.plant import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


class CurrentUser:
    def __init__(self, id: uuid.UUID, role: UserRole, plant_id: uuid.UUID | None):
        self.id = id
        self.role = role
        self.plant_id = plant_id  # None = corporate-level

    @property
    def is_corporate(self) -> bool:
        return self.plant_id is None


def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> CurrentUser:
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Belum login")
    try:
        payload = decode_token(token)
    except ValueError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token bukan access token")

    user = db.get(User, uuid.UUID(payload["sub"]))
    if not user or not user.is_active or user.deleted_at is not None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User tidak aktif atau tidak ditemukan")

    # plant_id di JWT divalidasi ulang terhadap data user di server (PRD §13.5) - tidak dipercaya mentah dari client.
    return CurrentUser(id=user.id, role=user.role, plant_id=user.plant_id)


def get_scoped_db(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[CurrentUser, Depends(get_current_user)],
) -> Session:
    """
    Menegakkan RLS di level DB (PRD §13.5): SET LOCAL app.current_plant_id
    pada transaksi yang sama sebelum query lain dijalankan. Ini lapisan kedua;
    filter plant_id eksplisit di query layer TETAP wajib (lihat app/repositories jika ada).
    """
    set_local_plant_id(db, str(current_user.plant_id) if current_user.plant_id else None)
    return db


def require_roles(*roles: UserRole):
    def _checker(current_user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if current_user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tidak punya akses untuk aksi ini")
        return current_user

    return _checker


def enforce_plant_scope(current_user: CurrentUser, resource_plant_id) -> None:
    """
    Defense-in-depth query-layer check (PRD §13.5).

    PENTING: ini TIDAK boleh dianggap opsional karena "RLS sudah menangani".
    Postgres Row-Level Security otomatis di-*bypass* oleh role superuser dan oleh
    pemilik tabel (table owner) untuk role apa pun, kecuali FORCE ROW LEVEL SECURITY
    diaktifkan (lihat migration 0003_app_role_and_force_rls.py) DAN koneksi aplikasi
    memakai role non-superuser yang bukan pemilik tabel. Karena kesalahan konfigurasi
    ini mudah terjadi (mis. DATABASE_URL memakai user "postgres" default), setiap
    endpoint yang mengambil satu resource by-ID WAJIB memanggil fungsi ini setelah
    fetch, dan setiap query list WAJIB memfilter plant_id secara eksplisit.
    """
    if current_user.plant_id is not None and str(current_user.plant_id) != str(resource_plant_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Data tidak ditemukan")


def resolve_effective_plant_id(current_user: CurrentUser, requested_plant_id: str | None) -> uuid.UUID | None:
    """
    Report/plant switcher (PRD §13.6): user plant-level SELALU dipaksa ke plant miliknya,
    parameter query string diabaikan/tidak dipercaya. User corporate boleh memilih plant
    tertentu lewat query param, atau None untuk melihat data gabungan semua plant.
    """
    if current_user.plant_id is not None:
        return current_user.plant_id
    if requested_plant_id:
        return uuid.UUID(requested_plant_id)
    return None
