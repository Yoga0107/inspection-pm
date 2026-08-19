// Service worker minimal untuk memenuhi syarat installability PWA (PRD §4.7.1/§4.7.2).
//
// CATATAN CAKUPAN: PRD merancang stack lengkap Serwist + Dexie (IndexedDB) dengan sync
// queue penuh (draft/submit/approve offline, idempotency, retry backoff — lihat §4.7.3
// s/d §4.7.5). Implementasi ini BARU mencakup precache app shell + strategi cache dasar
// supaya app installable dan tetap bisa dibuka saat offline (menampilkan shell + data
// terakhir yang di-cache). Sync queue offline penuh (IndexedDB Dexie, antrian FIFO per
// task, upload foto offline) BELUM diimplementasikan — TODO signifikan untuk M3 (§11).

const CACHE_VERSION = "pm-shell-v1";
const APP_SHELL = ["/", "/login", "/manifest.json", "/icon-192.png", "/icon-512.png"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_VERSION).then((cache) => cache.addAll(APP_SHELL)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE_VERSION).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return; // POST/PUT/PATCH (submit, draft, approve) tidak dicache SW, sesuai §4.7.2

  const url = new URL(request.url);

  // Network-first untuk data API (task list, assets, dst) dengan fallback ke cache saat offline.
  if (url.pathname.startsWith("/api/v1/")) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          const clone = res.clone();
          caches.open(CACHE_VERSION).then((cache) => cache.put(request, clone));
          return res;
        })
        .catch(() => caches.match(request))
    );
    return;
  }

  // Cache-first untuk app shell / aset statis.
  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request))
  );
});
