// Service worker temporal: retira al anterior. Borra las copias guardadas, se desregistra y recarga las
// pestanas una sola vez para que carguen la version actual. La app ya no registra ningun service worker.
// El modo sin señal de los pases se vuelve a activar despues, con una version nueva y probada.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil((async () => {
  const claves = await caches.keys();
  await Promise.all(claves.map((k) => caches.delete(k)));
  await self.registration.unregister();
  const ventanas = await self.clients.matchAll({ type: "window" });
  ventanas.forEach((c) => c.navigate(c.url));
})()));
