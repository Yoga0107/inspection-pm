# Plant Maintenance — Modul Inspeksi

Monorepo aplikasi manajemen inspeksi & perawatan plant: multi-plant, RBAC 3 role
(technician, supervisor, planner_manager), equipment tree, checklist berbasis
threshold (Normal/Critical/Super Critical), alur approval berjenjang, auto-finding,
audit log, dan notifikasi Web Push.

```
.
├── apps/
│   ├── api/     Backend — FastAPI + PostgreSQL + Celery (lihat apps/api/README.md)
│   └── web/     Frontend — Next.js 15 (App Router) + React 19 (lihat apps/web/README.md)
├── docker-compose.yml   Menjalankan seluruh stack (api, web, postgres, redis, minio)
└── .gitignore
```

## Tech stack

| Layer | Teknologi |
|---|---|
| Backend | FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16 (RLS + `ltree` + `pg_trgm`), Celery + Redis, S3/MinIO |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, TanStack Query, Zustand, Axios |
| Auth | JWT (access + refresh token), password hashing Argon2 |
| Infra dev | Docker Compose (Postgres, Redis, MinIO) |

## Menjalankan cepat (Docker, direkomendasikan)

Prasyarat: Docker & Docker Compose.

```bash
git clone <url-repo-anda>
cd <nama-repo>

# siapkan env backend
cp apps/api/.env.example apps/api/.env
# (opsional) siapkan env frontend, default sudah cocok untuk Docker Compose
cp apps/web/.env.local.example apps/web/.env.local

docker compose up --build
```

Setelah container `postgres` sehat, jalankan migrasi & seed data di terminal baru:

```bash
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

- Web: http://localhost:3000
- API + dokumentasi interaktif: http://localhost:8000/docs

Akun contoh setelah seed (password: `Password123!`) ada di [`apps/api/README.md`](apps/api/README.md#login-contoh-setelah-seed).

## Menjalankan tanpa Docker

Lihat masing-masing README untuk setup manual:

- Backend: [`apps/api/README.md`](apps/api/README.md)
- Frontend: [`apps/web/README.md`](apps/web/README.md)

## Struktur & keputusan desain

Detail arsitektur (RLS multi-plant, soft delete, auto-finding, offline sync, dsb.)
didokumentasikan lengkap di README masing-masing aplikasi:

- [`apps/api/README.md`](apps/api/README.md) — struktur backend, keputusan desain, catatan keamanan, gap yang belum diimplementasikan.
- [`apps/web/README.md`](apps/web/README.md) — struktur halaman, cara integrasi ke backend, gap PWA offline.

## Status pengembangan

Sejumlah bagian masih berupa TODO (idempotency cache di Redis, rate limiting,
test suite otomatis, offline PWA penuh, riwayat inspeksi per aset, dll). Lihat
bagian "Yang belum diimplementasikan penuh" di masing-masing README aplikasi
sebelum digunakan di produksi.

## Kontribusi

1. Buat branch dari `main`: `git checkout -b fitur/nama-fitur`
2. Commit dengan pesan yang jelas
3. Buka Pull Request

## Lisensi

[MIT](LICENSE) — sesuaikan atau ganti sesuai kebutuhan organisasi Anda.
