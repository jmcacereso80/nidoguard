// Service worker: la app se instala como PWA y el pase de visita (/v/...) se puede recargar sin señal.
// Es pequeño a propósito; Serwist lo reemplazará con el resto del cache de la app.
const CACHE = "nidoguard-v2"; // v2: siempre pide la version mas reciente; la copia guardada solo sirve sin señal
const PASE = /^\/v\/[^/]+\/?$/;

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(
  caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())
));

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return; // las acciones del pase (claim, view, start) son POST: siempre van a la red
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  const esPase = req.mode === "navigate" && PASE.test(url.pathname);
  const esEstatico = url.pathname.startsWith("/_next/static/");
  if (!esPase && !esEstatico) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try { // siempre primero la red: la version mas reciente. Si no hay señal, la ultima copia guardada.
      const res = await fetch(req);
      if (res.ok) cache.put(req, res.clone());
      return res;
    } catch {
      const hit = await cache.match(req);
      if (hit) return hit;
      throw new Error("sin señal y sin copia guardada");
    }
  })());
});
