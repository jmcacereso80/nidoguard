// Service worker SOLO para notificaciones. No guarda copias de nada ni toca las peticiones de la app (por eso vive en su propio alcance).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch { d = {}; }
  const title = d.title || "NidoGuard";
  event.waitUntil(self.registration.showNotification(title, {
    body: d.body || "", tag: d.tag || undefined, data: { url: d.url || "/inicio" },
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || "/inicio";
  event.waitUntil((async () => {
    const abiertas = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const w of abiertas) {
      if ("focus" in w) { await w.focus(); if ("navigate" in w) { try { await w.navigate(url); } catch {} } return; }
    }
    await self.clients.openWindow(url);
  })());
});
