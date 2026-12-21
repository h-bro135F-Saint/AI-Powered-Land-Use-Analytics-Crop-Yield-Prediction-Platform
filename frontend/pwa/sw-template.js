/* TerraYeld 2 service worker. Generated at build time from frontend/pwa/sw-template.js:
   __VERSION__ and __PRECACHE__ are filled in by the build (see vite.config.js).

   What it does:
   - Keeps the app itself (HTML, JS, CSS, icons) on the phone, so it opens with no signal.
   - Pages: tries the network first (fresh deploys show up), falls back to the saved copy
     after a few seconds or when offline.
   - Never touches /api: analyses, login and account data always go to the server and are
     never stored by the worker, so one person's data can't be served to another.
   - A new version waits until the user taps "Reload" in the app (message SKIP_WAITING). */
const VERSION = '__VERSION__'
const CACHE = `ty-shell-${VERSION}`
const PRECACHE = __PRECACHE__
const NETWORK_TIMEOUT_MS = 4000

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)))
})

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys()
    await Promise.all(keys.filter((k) => k.startsWith('ty-shell-') && k !== CACHE).map((k) => caches.delete(k)))
    await self.clients.claim()
  })())
})

self.addEventListener('message', (event) => {
  if (event.data === 'SKIP_WAITING') self.skipWaiting()
})

function withTimeout(promise, ms) {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error('timeout')), ms)
    promise.then((r) => { clearTimeout(t); resolve(r) }, (e) => { clearTimeout(t); reject(e) })
  })
}

async function pageFromNetworkOrCache(request) {
  const cache = await caches.open(CACHE)
  try {
    const res = await withTimeout(fetch(request), NETWORK_TIMEOUT_MS)
    if (res.ok) {
      cache.put('/index.html', res.clone())
      return res
    }
    throw new Error(`status ${res.status}`)
  } catch {
    return (await cache.match('/index.html')) || (await cache.match('/')) || Response.error()
  }
}

async function cacheFirst(request) {
  const cache = await caches.open(CACHE)
  const hit = await cache.match(request)
  if (hit) return hit
  const res = await fetch(request)
  if (res.ok) cache.put(request, res.clone())
  return res
}

async function staleWhileRevalidate(request) {
  const cache = await caches.open(CACHE)
  const hit = await cache.match(request)
  const fresh = fetch(request).then((res) => {
    if (res.ok) cache.put(request, res.clone())
    return res
  }).catch(() => hit || Response.error())
  return hit || fresh
}

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return // map tiles, etc.: browser default
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/_vercel/')) return
  if (request.mode === 'navigate') {
    event.respondWith(pageFromNetworkOrCache(request))
  } else if (url.pathname.startsWith('/assets/')) {
    event.respondWith(cacheFirst(request)) // file names carry a content hash
  } else {
    event.respondWith(staleWhileRevalidate(request))
  }
})
