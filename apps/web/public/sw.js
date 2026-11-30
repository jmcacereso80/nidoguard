// Service worker: la app se instala como PWA y el pase de visita (/v/...) se puede recargar sin señal.
// Es pequeño a propósito; Serwist lo reemplazará con el resto del cache de la app.
const CACHE = "nidoguard-v1";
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
    if (esEstatico) { // los archivos de la app no cambian: primero el guardado
      const hit = await cache.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) cache.put(req, res.clone());
      return res;
    }
    try { // el pase: primero la red; si no hay señal, la última copia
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
