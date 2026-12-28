// Minimal safe service worker for mobile PWA installability.
// NEVER caches /api/*, /admin/*, or authenticated responses.
self.addEventListener('install', () => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);
  if (
    event.request.method !== 'GET' ||
    url.origin !== self.location.origin ||
    url.pathname.startsWith('/api/') ||
    url.pathname.startsWith('/admin') ||
    url.pathname.startsWith('/media/') ||
    event.request.headers.has('range')
  ) {
    return;
  }
  event.respondWith(fetch(event.request));
});
