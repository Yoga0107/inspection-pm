"""
Script standalone untuk men-generate inspection_tasks hari ini dari inspection_schedules
yang aktif -- TANPA perlu Redis + Celery worker + beat berjalan.

KONTEKS: secara normal, membuat jadwal (schedule) lewat UI/API TIDAK langsung membuat
task. Task baru dibuat oleh job terjadwal `generate_daily_tasks` (Celery beat, jalan
tiap 00:05 -- lihat app/worker.py) yang memanggil service yang sama dengan script ini
(app/services/scheduling.py::generate_tasks_for_date). Kalau Anda tidak menjalankan
Redis + `celery -A app.worker worker` + `celery -A app.worker beat`, task tidak akan
pernah muncul otomatis walau schedule sudah dibuat -- ini kemungkinan besar sebab task
tidak muncul di sisi teknisi.

Untuk PRODUKSI, tetap jalankan Celery worker + beat (lihat README bagian Celery).
Script ini untuk DEVELOPMENT tanpa Docker/Celery, dipanggil manual tiap kali Anda perlu
task hari ini muncul:

    python -m app.generate_tasks_now
    python -m app.generate_tasks_now --date 2026-08-20   # untuk tanggal tertentu

Aman dipanggil berulang (idempotent) -- tidak membuat duplikat task untuk
(schedule_id, due_date, assigned_user_id) yang sama.
"""
import argparse
from datetime import date

from app.core.database import SessionLocal
from app.services.scheduling import generate_tasks_for_date, mark_overdue


def run(target_date: date) -> None:
    db = SessionLocal()
    try:
        result = generate_tasks_for_date(db, target_date=target_date)
        print(f"Task dibuat untuk {target_date}: {result['created']}")
        if result["schedules_skipped_no_assignee"]:
            print(
                "Schedule dilewati karena tidak ada assigned_user_id / tidak ada user "
                "aktif dengan assigned_role yang cocok di plant tsb:",
                result["schedules_skipped_no_assignee"],
            )

        overdue_count = mark_overdue(db, as_of=date.today())
        if overdue_count:
            print(f"Task yang ditandai overdue (due_date < hari ini, belum submitted): {overdue_count}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate inspection_tasks hari ini dari schedule aktif.")
    parser.add_argument("--date", help="Tanggal target format YYYY-MM-DD, default hari ini", default=None)
    args = parser.parse_args()
    target = date.fromisoformat(args.date) if args.date else date.today()
    run(target)