const CACHE = 'anesth-calc-v5';
const ASSETS = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icon-192.png',
  './icon-512.png',
  './apple-touch-icon.png'
];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS.map(path => new Request(new URL(path, self.registration.scope), { cache: 'reload' })))).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => /^anesth-calc-v\d+$/.test(k) && k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// Cache only this app's shell; leave sibling applications and requests alone.
const SHELL_PATHS = new Set(ASSETS.map(path => new URL(path, self.registration.scope).pathname));
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin || !SHELL_PATHS.has(url.pathname)) return;
  const key = new URL(url.pathname, url.origin).href;
  const cache = caches.open(CACHE);
  const network = fetch(e.request).then(response => ({
    response, copy: response.ok ? response.clone() : null
  })).catch(() => null);
  e.waitUntil(Promise.all([cache,network]).then(([c,n]) => n?.copy && c.put(key,n.copy)).catch(() => {}));
  e.respondWith(cache.then(c => c.match(key)).catch(() => null)
    .then(hit => hit || network.then(n => n?.response || Response.error())));
});
