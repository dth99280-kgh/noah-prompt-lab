/* NOAH AI PROMPT LAB — Service Worker (오프라인 셸 캐시 · 네트워크 우선)
   정적 자산도 네트워크 우선(HTTP 캐시 재검증)으로 받아 버전이 섞이지 않게 하고,
   install 때는 cache: 'reload'로 받아 GitHub Pages의 HTTP 캐시(max-age=600)에 남은 옛 파일이
   새 캐시에 들어가지 않게 한다. 페이지는 ?v=<APP_VERSION> 쿼리를 붙여 요청하지만
   캐시 키는 쿼리를 뺀 주소로 통일한다(PRECACHE와 일치). */
const CACHE_NAME = 'noah-prompt-lab-v2.7.0-r1';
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
  './js/csv.js',
  './js/folds.js',
  './js/shortcuts.js',
  './js/help.js',
  './js/data-library66.js',
  './js/data/codes-607.js',
  './js/data/recon-300.js',
  './js/data/merge-78.js',
  './js/data/pending-150.js',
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

// 버전 쿼리(?v=)를 뺀 캐시 키 — index.html의 ?v=<버전> 요청과 PRECACHE(순수 경로)를 같은 키로 묶는다.
function cacheKey(req) {
  const url = new URL(req.url);
  url.searchParams.delete('v');
  url.hash = '';
  return url.href;
}

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE.map((u) => new Request(u, { cache: 'reload' }))))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting())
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

  // v2.0: 정적 자산·페이지 이동 모두 네트워크 우선(cache: 'no-cache'로 HTTP 캐시 재검증) → 실패(오프라인)하면 캐시.
  const network = fetch(req, { cache: 'no-cache' }).then((res) => {
    if (res && res.ok) {
      const copy = res.clone();
      caches.open(CACHE_NAME).then((c) => c.put(cacheKey(req), copy)).catch(() => {});
    }
    return res;
  });

  if (req.mode === 'navigate') {
    event.respondWith(
      network.catch(() => caches.match(cacheKey(req)).then((r) => r || caches.match('./index.html') || caches.match('./')))
    );
    return;
  }
  event.respondWith(network.catch(() => caches.match(cacheKey(req)).then((r) => r || caches.match(req))));
});
