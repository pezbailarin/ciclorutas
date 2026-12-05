'use strict';
/*__PWA_CONFIG__*/
// Only immutable-by-release public application code. No API responses, HTML
// from Flask, maps, photos, credentials, or personal data enter Cache Storage.
const PREFIX = 'ciclorutas-static-';
const CACHE = PREFIX + RELEASE;
const FALLBACK = '/static/pwa/unavailable.html';
const origin = self.location.origin;
const absolute = path => new URL(path, origin).href;
const publicRequest = path => new Request(absolute(path), {
  credentials: 'omit', cache: 'no-store', redirect: 'error'
});
function isCode(url) {
  return url.origin === origin && ASSETS.has(url.pathname) &&
    url.search === '?v=' + encodeURIComponent(RELEASE);
}
function validResponse(response, path) {
  if (!response.ok || response.redirected || response.status !== 200 ||
      response.type !== 'basic' || response.headers.has('Content-Range')) return false;
  const mime = (response.headers.get('Content-Type') || '').toLowerCase();
  return path.endsWith('.js') ? /(?:javascript|ecmascript)/.test(mime) :
    path.endsWith('.css') ? mime.startsWith('text/css') : mime.startsWith('text/html');
}
self.addEventListener('install', event => {
  // No skipWaiting here: open sessions and operations stay untouched.
  event.waitUntil((async () => {
    const response = await fetch(publicRequest(FALLBACK));
    if (!validResponse(response, FALLBACK)) throw new Error('Invalid public fallback');
    const cache = await caches.open(CACHE);
    await cache.put(absolute(FALLBACK), response);
  })());
});
self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(PREFIX) && name !== CACHE) await caches.delete(name);
    }
    // Do not claim or reload open, uncontrolled windows automatically.
  })());
});
async function navigation(request) {
  try {
    const response = await fetch(request, {cache:'no-store'});
    if (![502,504].includes(response.status)) return response;
    throw new Error('Gateway unavailable');
  } catch (_) {
    const cached = await caches.match(absolute(FALLBACK), {cacheName:CACHE}).catch(()=>undefined);
    return cached || new Response('Servidor no disponible. Comprueba Internet y Tailscale y vuelve a abrir Ciclorutas.', {
      status:503, headers:{'Content-Type':'text/plain; charset=utf-8','Cache-Control':'no-store'}
    });
  }
}
async function code(url) {
  const key = url.href;
  let cache;
  try {
    cache = await caches.open(CACHE);
    const hit = await cache.match(key);
    if (hit) return hit;
  } catch (_) { /* Quota or disabled storage: online use remains available. */ }
  const response = await fetch(publicRequest(key));
  if (cache && validResponse(response,url.pathname) &&
      response.headers.get('X-Ciclorutas-Release') === RELEASE) {
    try { await cache.put(key,response.clone()); } catch (_) {}
  }
  return response;
}
self.addEventListener('fetch', event => {
  const request = event.request, url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== origin || request.headers.has('Range')) return;
  if (request.mode === 'navigate' && (url.pathname === '/' || url.pathname === '/login')) {
    event.respondWith(navigation(request));
  } else if (isCode(url) && ['script','style'].includes(request.destination)) {
    event.respondWith(code(url));
  }
});
self.addEventListener('message', event => {
  if (event.data?.type !== 'CICLORUTAS_ACTIVATE' || !event.source?.id) return;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({type:'window',includeUncontrolled:true});
    if (windows.some(client => client.id !== event.source.id)) {
      event.source.postMessage({type:'CICLORUTAS_UPDATE_BLOCKED'});
      return;
    }
    await self.skipWaiting();
  })());
});
