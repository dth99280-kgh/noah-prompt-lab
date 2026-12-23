/* NOAH AI PROMPT LAB v1.5 — Service Worker (오프라인 셸 캐시) */
const CACHE_NAME = 'noah-prompt-lab-v1.5.0-r1';
const PRECACHE = [
  './',
  './index.html',
  './manifest.webmanifest',
  './css/styles.css',
  './js/app.js',
  './js/router.js',
  './js/appearance.js',
  './js/constants.js',
  './js/store.js',
  './js/ui.js',
  './js/audit.js',
  './js/idb.js',
  './js/diff.js',
  './js/snapshot-diff.js',
  './js/research-io.js',
  './js/shortcuts.js',
  './js/help.js',
  './js/data-library66.js',
  './js/views/dashboard.js',
  './js/views/studio.js',
  './js/views/codes.js',
  './js/views/library.js',
  './js/views/image.js',
  './js/views/experiment.js',
  './js/views/research.js',
  './js/views/history.js',
  './js/views/settings.js',
  './icons/icon.svg',
  './icons/icon-192.png',
  './icons/icon-512.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE)).then(() => self.skipWaiting()).catch(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // 페이지 이동은 네트워크 우선(업데이트 즉시 반영) → 실패 시 캐시
  if (req.mode === 'navigate') {
    event.respondWith(
      fetch(req).then((res) => {
        const copy = res.clone();
        caches.open(CACHE_NAME).then((c) => c.put('./index.html', copy)).catch(() => {});
        return res;
      }).catch(() => caches.match('./index.html').then((r) => r || caches.match('./')))
    );
    return;
  }

  // 정적 자산은 캐시 우선 → 네트워크 갱신
  event.respondWith(
    caches.match(req).then((cached) => {
      if (cached) return cached;
      return fetch(req).then((res) => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
        }
        return res;
      });
    })
  );
});
