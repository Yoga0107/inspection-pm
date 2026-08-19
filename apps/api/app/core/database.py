from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from app.core.config import settings

engine = create_engine(settings.DATABASE_URL, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    pass


def get_db():
    """
    FastAPI dependency: satu DB session per request.
    plant_id scoping (SET LOCAL app.current_plant_id) dipasang terpisah
    lewat dependency `scoped_db` di app.core.deps, setelah user teridentifikasi.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def set_local_plant_id(db, plant_id: str | None) -> None:
    """
    Menegakkan isolasi multi-plant di level database (defense-in-depth, lihat PRD §13.5).
    Dipanggil di awal transaksi request setelah user & plant context diketahui.
    plant_id None -> user corporate-level, RLS policy mengizinkan lihat semua plant.
    """
    if plant_id is None:
        db.execute(text("SET LOCAL app.current_plant_id = ''"))
    else:
        db.execute(text("SET LOCAL app.current_plant_id = :pid"), {"pid": str(plant_id)})
