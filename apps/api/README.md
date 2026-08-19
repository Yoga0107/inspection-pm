# Plant Maintenance API — Modul Inspeksi (Backend)

Implementasi backend sesuai `PRD_Ready.md`: FastAPI + PostgreSQL, multi-plant dengan
isolasi Row-Level Security, RBAC 3 role (technician, supervisor, planner_manager),
equipment tree 5 level, checklist berbasis threshold (Normal/Critical/Super Critical),
alur submit → approval berjenjang, auto-finding, audit log, soft delete, dan bulk import.

## Menjalankan (Docker, direkomendasikan)

```bash
cp .env.example .env
docker compose up --build
```

Setelah container `postgres` sehat, jalankan migrasi & seed data dari container `api`:

```bash
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

API akan berjalan di `http://localhost:8000`, dokumentasi interaktif di
`http://localhost:8000/docs`.

## Menjalankan tanpa Docker

Prasyarat: PostgreSQL 16 (dengan ekstensi `ltree` dan `pg_trgm` tersedia), Redis (opsional
untuk fitur background job).

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # sesuaikan DATABASE_URL
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

## Login contoh (setelah seed)

Semua user seed memakai password `Password123!`.

| Email | Role | Plant |
|---|---|---|
| corporate.manager@example.com | planner_manager | corporate (semua plant) |
| planner.a@example.com | planner_manager | Plant A |
| supervisor.a@example.com | supervisor | Plant A |
| technician.a@example.com | technician | Plant A |
| planner.b@example.com / supervisor.b@... / technician.b@... | — | Plant B |

`POST /api/v1/auth/login` → `{ access_token, refresh_token }`. Sertakan
`Authorization: Bearer <access_token>` di setiap request berikutnya.

## Struktur proyek

```
app/
  core/       config, database (session + RLS SET LOCAL), security (JWT/argon2), deps (auth/RBAC)
  models/     SQLAlchemy models (mengikuti skema §8 PRD)
  schemas/    Pydantic request/response
  api/v1/     router per domain (auth, plants, assets, checklist, schedules, tasks, findings,
              sync_uploads, audit, reports, imports)
  services/   audit log writer, evaluasi threshold + auto-finding
  seed.py     data contoh dev/demo
  worker.py   stub Celery task (generate task harian, overdue) — TODO
alembic/      migration (0001_initial mencakup seluruh tabel + RLS policy)
```

## Keputusan desain penting

- **Multi-plant isolation (PRD §13.5)**: dua lapis. (1) Postgres Row-Level Security
  diaktifkan di migration awal lewat `SET LOCAL app.current_plant_id`, dipasang oleh
  dependency `get_scoped_db`. (2) Query layer di setiap router tetap memfilter eksplisit
  sesuai `current_user.plant_id` sebagai defense-in-depth.
- **Soft delete** hanya untuk tabel master (plants, users, asset_nodes, checklist_*,
  inspection_schedules) — lihat `SoftDeleteMixin`. Data transaksional inti
  (inspection_tasks/results/photos, findings) **tidak** soft delete, sesuai retensi 3 tahun.
- **Auto-finding**: evaluasi threshold dijalankan saat `POST /tasks/{id}/submit`
  (`app/services/threshold.py`). Item yang jatuh ke pita Critical/Super Critical otomatis
  membuat baris di `findings`.
- **Audit log**: setiap create/update/delete/restore/import/approve/reject pada endpoint
  yang relevan memanggil `write_audit_log()` dalam transaksi yang sama.
- **Equipment tree**: kolom `path` bertipe `ltree` di Postgres untuk query subtree cepat
  (index GiST); pencarian nama pakai `pg_trgm`.
- **Offline sync (PRD §4.7)**: `PUT /tasks/{id}/draft` idempotent untuk simpan progres,
  `POST /tasks/{id}/submit` menerima header `Idempotency-Key` untuk mencegah duplikasi saat
  retry jaringan tidak stabil. Foto diunggah lewat presigned URL (`POST /uploads/presign`).

## Catatan keamanan penting: koneksi database

Multi-plant isolation memakai dua lapis (PRD §13.5): Postgres Row-Level Security (RLS)
DAN filter `plant_id` eksplisit di setiap query router (`app/api/v1/*.py`, lihat helper
`enforce_plant_scope()` di `app/core/deps.py`). Lapis kedua ini yang **aktif secara nyata**
untuk setup dev di atas, karena RLS di Postgres otomatis di-*bypass* oleh role superuser
dan pemilik tabel — dan `DATABASE_URL` default (`postgres:postgres`) di `.env.example` /
`docker-compose.yml` memakai role tersebut. Untuk deployment produksi, buat role
non-superuser khusus aplikasi yang **bukan** pemilik tabel, lalu jalankan
`ALTER TABLE <tabel> FORCE ROW LEVEL SECURITY` supaya RLS benar-benar jadi lapis
pertahanan tambahan, bukan sekadar dekorasi. Untuk kebutuhan development ini belum wajib
karena filter eksplisit di query layer sudah menutup celah tersebut.

## Yang belum diimplementasikan penuh (perlu lanjutan)

- Idempotency cache pada `submit_task` masih in-memory (dev only) — pindahkan ke Redis
  untuk produksi (multi-worker).
- Rate limiting, refresh-token revocation/blacklist, dan test suite otomatis belum dibuat.
- Notifikasi finding Super Critical baru mencakup **Web Push** (lihat `app/services/notification.py`
  dan `/api/v1/notifications/*`); kanal email belum ditambahkan.
- Generate task harian (`app/services/scheduling.py`) memakai konvensi sederhana untuk
  frequency non-daily (`weekly` = tiap Senin, `monthly` = tanggal 1) karena skema belum
  punya kolom hari/tanggal spesifik — lihat komentar TODO di file tersebut untuk penyempurnaan.
- Penjadwalan Celery beat (`app/worker.py`) berjalan di waktu server (UTC), belum
  menyesuaikan `plants.timezone` per plant secara individual.

## Fitur baru pada iterasi ini

- **Bulk import lengkap 4 entity**: `asset_nodes`, `checklist_items`,
  `checklist_item_thresholds`, `inspection_schedules` — masing-masing punya validator FK
  cross-reference dan logic upsert sendiri (`app/api/v1/imports.py`).
- **Generate task otomatis + overdue** (`app/services/scheduling.py`, dipanggil dari
  `app/worker.py` via Celery beat: `generate-daily-tasks` tengah malam, `mark-overdue-tasks`
  tiap jam).
- **Web Push notification** untuk finding Super Critical: model `push_subscriptions`
  (migration `0002_push_subscriptions`), service `app/services/notification.py` (pakai
  `pywebpush` + VAPID), endpoint `GET /notifications/vapid-public-key`,
  `POST /notifications/subscribe`, `POST /notifications/unsubscribe`. Hook terpasang di
  `POST /tasks/{id}/submit` — begitu ada jawaban yang jatuh ke pita Super Critical,
  Supervisor & Planner/Manager plant terkait langsung menerima push.
  Generate VAPID key pair dengan `npx web-push generate-vapid-keys` dan isi di `.env`.
