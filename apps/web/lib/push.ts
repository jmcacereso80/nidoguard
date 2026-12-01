/** Notificaciones push en la PWA. Todo se decide en el navegador: soporte, permiso y suscripción. */
export type PushState = "no_soportado" | "iphone_sin_instalar" | "bloqueado" | "apagado" | "activo";

export function urlBase64ToUint8Array(b64: string): Uint8Array<ArrayBuffer> {
  const pad = "=".repeat((4 - (b64.length % 4)) % 4);
  const raw = atob((b64 + pad).replace(/-/g, "+").replace(/_/g, "/"));
  const out = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
  return out;
}

/** iPhone solo recibe notificaciones si la app está agregada a la pantalla de inicio. */
export function esIphoneSinInstalar(ua: string, standalone: boolean): boolean {
  return /iphone|ipad|ipod/i.test(ua) && !standalone;
}

export const SW_URL = "/notificaciones/sw.js";
export const SW_SCOPE = "/notificaciones/";

async function registro() {
  return (await navigator.serviceWorker.getRegistration(SW_SCOPE)) ?? (await navigator.serviceWorker.register(SW_URL, { scope: SW_SCOPE }));
}

export async function estadoPush(): Promise<PushState> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
    const standalone = typeof window !== "undefined" && (window.matchMedia?.("(display-mode: standalone)").matches || (navigator as { standalone?: boolean }).standalone === true);
    return typeof navigator !== "undefined" && esIphoneSinInstalar(navigator.userAgent, !!standalone) ? "iphone_sin_instalar" : "no_soportado";
  }
  if (Notification.permission === "denied") return "bloqueado";
  const reg = await navigator.serviceWorker.getRegistration(SW_SCOPE);
  const sub = await reg?.pushManager.getSubscription();
  return sub && Notification.permission === "granted" ? "activo" : "apagado";
}

type Api = <T>(path: string, init?: RequestInit) => Promise<T>;

export async function activarPush(api: Api): Promise<PushState> {
  const cfg = await api<{ enabled: boolean; public_key: string }>("/push/config");
  if (!cfg.enabled || !cfg.public_key) return "no_soportado";
  const permiso = await Notification.requestPermission();
  if (permiso !== "granted") return permiso === "denied" ? "bloqueado" : "apagado";
  const reg = await registro();
  await navigator.serviceWorker.ready;
  const sub = (await reg.pushManager.getSubscription()) ?? (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(cfg.public_key) }));
  await api("/push/subscribe", { method: "POST", body: JSON.stringify(sub.toJSON()) });
  return "activo";
}

export async function apagarPush(api: Api): Promise<PushState> {
  const reg = await navigator.serviceWorker.getRegistration(SW_SCOPE);
  const sub = await reg?.pushManager.getSubscription();
  if (sub) {
    await api("/push/unsubscribe", { method: "POST", body: JSON.stringify({ endpoint: sub.endpoint }) });
    await sub.unsubscribe();
  }
  return "apagado";
}
