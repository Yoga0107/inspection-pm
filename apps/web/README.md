# Plant Maintenance — Web (Frontend)

Next.js 15 (App Router, React 19, TypeScript) + Tailwind CSS + TanStack Query, terintegrasi
langsung ke backend FastAPI di `apps/api`. Lihat `PRD_Ready.md` §7 untuk tech stack lengkap.

## Menjalankan (bersama backend, direkomendasikan)

Dari root repo:

```bash
cp apps/api/.env.example apps/api/.env
docker compose up --build
```

Tunggu `postgres` sehat, lalu di terminal baru:

```bash
docker compose exec api alembic upgrade head
docker compose exec api python -m app.seed
```

Buka **http://localhost:3000** — login dengan salah satu akun seed (lihat `apps/api/README.md`),
misalnya `technician.a@example.com` / `Password123!`.

## Menjalankan frontend saja (backend sudah jalan terpisah)

```bash
cd apps/web
cp .env.local.example .env.local   # sesuaikan API_BASE_URL kalau backend tidak di localhost:8000
npm install
npm run dev
```

Buka **http://localhost:3000**.

## Cara kerja integrasi ke backend

- `next.config.mjs` melakukan **rewrite** `/api/v1/*` → `${API_BASE_URL}/api/v1/*`, sehingga
  browser hanya bicara ke satu origin (Next.js), menghindari isu CORS (sesuai PRD §7 "Pola
  integrasi": *Next.js memanggil FastAPI melalui REST*).
- `src/lib/api.ts` — axios client dengan interceptor JWT (`Authorization: Bearer`) dan
  auto-refresh token saat 401 (pakai `/auth/refresh`).
- `src/lib/endpoints/*.ts` — satu file per domain, memetakan 1:1 ke endpoint backend (§9 PRD).
- `src/types/index.ts` — tipe TypeScript ditulis manual mengikuti schema Pydantic backend.
  PRD §7.1 menyarankan generate otomatis dari OpenAPI (`openapi-typescript`) ke
  `packages/shared-contracts` — **belum diimplementasikan**, TODO untuk iterasi berikutnya
  supaya perubahan kontrak backend langsung ketahuan lewat type error saat build frontend.

## Struktur halaman

| Route | Role | Fungsi |
|---|---|---|
| `/login` | semua | Login |
| `/dashboard` | semua | Ringkasan harian (`GET /reports/daily-summary`) |
| `/inspection` | technician | Daftar task hari ini |
| `/inspection/[taskId]` | technician | Form inspeksi: start → isi checklist (live threshold preview) → submit |
| `/approvals` | supervisor, planner_manager | Antrean approval berjenjang |
| `/findings` | semua | Daftar finding + update status (open→acknowledged→closed) |
| `/assets` | semua | Equipment tree + pencarian |
| `/admin/checklist` | planner_manager | Master checklist item + threshold |
| `/admin/schedules` | planner_manager | Jadwal inspeksi |
| `/admin/imports` | planner_manager | Bulk import (template → upload → preview → commit) |
| `/admin/audit-logs` | planner_manager | Audit log (read-only) |
| `/admin/plants` | planner_manager | Daftar plant |

## Perubahan yang ditambahkan ke backend saat integrasi ini

- **`GET /api/v1/checklist-templates`** (baru) — endpoint ini tidak ada di daftar API PRD §9,
  tapi tanpa endpoint ini UI admin tidak punya cara mengambil daftar `template_id` yang valid
  untuk membuat checklist item baru. Ditambahkan di `apps/api/app/api/v1/checklist_templates.py`.

## Keamanan yang sudah ditangani

- **CVE-2025-66478** (RCE kritis, CVSS 10.0) dan 3 CVE terkait lainnya di Next.js/React Server
  Components — dependency dikunci ke `next@15.1.11` (sudah dipatch), diverifikasi dengan
  `npx fix-react2shell-next --dry-run` (bersih, 0 kerentanan).

## Yang belum diimplementasikan penuh (gap diketahui, lihat PRD §4.7 & §11 M3)

- **Offline PWA penuh** (Dexie/IndexedDB, sync queue FIFO per task, retry backoff,
  idempotency untuk draft/submit/approve, upload foto offline via Background Sync API).
  Saat ini baru ada:
  - `public/manifest.json` — installable (icon 192/512/maskable, `start_url`, dll)
  - `public/sw.js` — service worker **minimal**: precache app shell + network-first untuk
    GET `/api/v1/*` dengan fallback ke cache. **Tidak ada** antrian offline untuk
    POST/PUT/PATCH (submit, draft, approve) — kalau offline saat aksi ini, request akan
    gagal (belum ada fallback ke IndexedDB).
  - Indikator koneksi di topbar masih pakai `navigator.onLine` polos, belum di-cross-check
    dengan `GET /sync/ping` sesuai rekomendasi PRD §4.7.7.
- **Upload foto** (item checklist tipe `photo`): sudah terintegrasi ke `POST /uploads/presign`
  dan upload langsung ke S3/MinIO, TAPI backend belum punya endpoint untuk menyimpan metadata
  foto ke tabel `inspection_photos` per task/item — sebagai jembatan sementara, referensi
  `object_key` dititipkan di field `note` jawaban. TODO backend: tambah
  `POST /tasks/{id}/photos`.
- **Alur resubmit setelah reject**: backend (`POST /tasks/{id}/submit`) saat ini hanya
  menerima status `pending`/`in_progress`, belum `rejected` — jadi walau PRD §3 mendeskripsikan
  task yang di-reject harus bisa direvisi & disubmit ulang oleh teknisi, ini belum berfungsi
  end-to-end. UI menampilkan catatan penolakan tapi form terkunci untuk kasus ini.
- **Riwayat hasil inspeksi per aset** (PRD §4.6): belum ada endpoint backend yang
  mengembalikan `inspection_results` tersimpan untuk sebuah task/aset, jadi UI belum bisa
  menampilkan riwayat inspeksi lengkap — baru status & catatan approval yang tersedia lewat
  `GET /tasks/{id}`.
- **shadcn/ui**: PRD menyebut shadcn/ui; karena CLI-nya butuh registry pull interaktif,
  komponen UI (`src/components/ui/*`) ditulis manual dengan Tailwind mengikuti gaya shadcn
  (bisa dimigrasi ke shadcn asli belakangan tanpa mengubah struktur halaman).
- **Testing**: Vitest + Playwright (disebut PRD §7) belum di-setup.

## Build & verifikasi

Sudah diverifikasi dengan `npm run build` (production build + type-check TypeScript penuh,
lolos tanpa error) dan pengujian integrasi langsung melawan backend sungguhan (login lewat
proxy, threshold evaluation client cocok dengan hasil backend).
