"use client";
import { use, useCallback, useEffect, useState } from "react";
import { Shell, Card, ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { API_URL } from "@/lib/api";
import { hourRange, longDay } from "@/lib/servicios";

type Vista = {
  equipo: string; marca: string | null; modelo: string | null; falla: string | null; trabajo: string | null; acceso: string | null;
  starts_at: string | null; ends_at: string | null; iniciada: string | null; servicios_previos: { servicio: string | null; fecha: string }[];
  llegada?: Llegada; verificar_url?: string;
};
/** Lo que falta para iniciar: estar en el domicilio y una selfie. cerca: no_requerida | pendiente | ok. cara: no_requerida | pendiente | enviada | rechazada | ok. */
type Llegada = { requiere_cerca: boolean; requiere_cara: boolean; requiere_pin?: boolean; cerca: string; cara: string; pin?: string; intentos_agotados: boolean; pin_intentos_agotados?: boolean };

type Ubicacion = { lat: number; lng: number; accuracy: number };
function ubicacion(): Promise<Ubicacion> {
  return new Promise((ok, no) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) { no(new Error("Tu teléfono no permite compartir la ubicación. Pídele a quien te contrató que confirme tu llegada.")); return; }
    navigator.geolocation.getCurrentPosition(
      (p) => ok({ lat: p.coords.latitude, lng: p.coords.longitude, accuracy: p.coords.accuracy }),
      () => no(new Error("Necesitamos tu ubicación para confirmar que llegaste. Permite la ubicación en tu teléfono e inténtalo de nuevo.")),
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 30000 },
    );
  });
}

/** Sin señal: la petición ni siquiera sale. Se distingue de un "no" del servidor para poder seguir con lo que ya se guardó. */
class SinSenal extends Error {}

async function post<T>(path: string, body?: object): Promise<T> {
  let res: Response;
  try { res = await fetch(`${API_URL}${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) }); }
  catch { throw new SinSenal("Sin señal"); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos abrir la visita. Inténtalo de nuevo.");
  return data as T;
}

function leer(k: string): string | null { try { return localStorage.getItem(k); } catch { return null; } }
function guardar(k: string, v: string | null) { try { if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, v); } catch { /* sin almacenamiento: solo funciona con señal */ } }

const falta = (l?: Llegada) => !!l && ((l.requiere_pin === true && l.pin !== "ok") || (l.requiere_cerca && l.cerca !== "ok") || (l.requiere_cara && l.cara !== "ok"));

function boton(l?: Llegada): string {
  if (!l) return "Iniciar trabajo";
  const listo = !falta(l);
  if (listo) return "Iniciar trabajo";
  if (l.requiere_pin && l.pin !== "ok") return "Confirmar PIN";
  if (l.cara === "enviada") return "Continuar mi verificación";
  return "Verificar mi llegada";
}

function Llegando({ l, pin, setPin }: { l: Llegada; pin: string; setPin: (v: string) => void }) {
  const fila = (ok: boolean, texto: string) => (
    <p className="flex items-center gap-2 text-[13.5px] leading-snug"><Icon name={ok ? "check" : "pin"} size={17} stroke={2.2} />{texto}</p>
  );
  return (
    <Card className="mt-4">
      <p className="text-[14.5px] font-extrabold">Antes de iniciar</p>
      <div className="mt-2 grid gap-1.5">
        {l.requiere_pin && fila(l.pin === "ok", l.pin === "ok" ? "PIN de la visita confirmado" : "Escribir el PIN de la visita")}
        {l.requiere_cerca && fila(l.cerca === "ok", l.cerca === "ok" ? "Confirmamos que estás en el domicilio" : "Confirmar que estás en el domicilio")}
        {l.requiere_cara && fila(l.cara === "ok", l.cara === "ok" ? "Identidad verificada con tu selfie" : l.cara === "enviada" ? "Estamos revisando tu selfie…" : "Verificar tu identidad con una selfie")}
      </div>
      {l.requiere_pin && l.pin !== "ok" && !l.pin_intentos_agotados && (
        <div className="mt-3">
          <label htmlFor="pin-visita" className="text-[13px] leading-snug text-muted">Pídele a quien te contrató el PIN de 6 dígitos que ve en su pantalla.</label>
          <input id="pin-visita" value={pin} onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="000000"
            className="mt-1 w-full rounded-2xl bg-white/80 px-4 py-3 text-center text-[26px] font-extrabold tracking-[0.35em] text-ink outline-none focus:ring-2 focus:ring-navy" />
        </div>
      )}
      {l.pin_intentos_agotados && <p className="mt-2 text-[13px] leading-snug text-muted">Ya no quedan intentos con este PIN. Pídele a quien te contrató un enlace nuevo.</p>}
      {l.cara === "rechazada" && !l.intentos_agotados && <p className="mt-2 text-[13px] leading-snug text-muted">No pudimos comprobar tu selfie. Intenta de nuevo con buena luz y sin lentes ni gorra.</p>}
      {l.intentos_agotados && <p className="mt-2 text-[13px] leading-snug text-muted">Ya no quedan intentos. Pídele a quien te contrató que confirme tu llegada desde su app.</p>}
    </Card>
  );
}

/** Pase de visita: sin sesión. El enlace se abre una vez; el navegador guarda la clave para poder recargar. Abrir = botón (POST), nunca solo cargar la página. */
export default function Pase({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const llave = `ng-pase-${token}`;
  const vistaKey = `ng-pase-vista-${token}`; // lo último que vimos, para poder recargar sin señal
  const inicioKey = `ng-pase-inicio-${token}`; // hora en que tocó "Iniciar" sin señal, pendiente de avisar
  const [v, setV] = useState<Vista | null>(null);
  const [offline, setOffline] = useState(false);
  const [pendiente, setPendiente] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [pin, setPin] = useState("");
  const [listo, setListo] = useState(false); // ya revisamos si este teléfono tenía la clave

  const mostrar = useCallback((x: Vista) => { setV(x); setOffline(false); guardar(vistaKey, JSON.stringify(x)); }, [vistaKey]);

  const ver = useCallback(async (key: string) => {
    try { mostrar(await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/view`, { key })); setErr(null); }
    catch (e) {
      if (e instanceof SinSenal) {
        const guardada = leer(vistaKey);
        if (guardada) { try { setV(JSON.parse(guardada) as Vista); setOffline(true); setErr(null); return; } catch { /* la copia no sirve */ } }
        setErr("No hay señal y esta visita aún no estaba guardada en tu teléfono. Busca señal o Wi-Fi un momento para abrirla.");
      } else setErr(e instanceof Error ? e.message : "Error");
    }
  }, [token, vistaKey, mostrar]);

  /** Avisa el inicio que se tocó sin señal. Si sigue sin señal, se queda guardado y se reintenta solo. */
  const sincronizar = useCallback(async () => {
    const hora = leer(inicioKey);
    const key = leer(llave);
    if (!hora || !key) return;
    try {
      mostrar(await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/start`, { key, started_at: hora }));
      guardar(inicioKey, null); setPendiente(null); setErr(null);
    } catch (e) { if (!(e instanceof SinSenal)) { guardar(inicioKey, null); setPendiente(null); setErr(e instanceof Error ? e.message : "Error"); } }
  }, [inicioKey, llave, token, mostrar]);

  useEffect(() => {
    const key = leer(llave);
    const hora = leer(inicioKey);
    if (hora) {
      setPendiente(hora);
      const guardada = leer(vistaKey);
      if (guardada) { try { setV({ ...(JSON.parse(guardada) as Vista), iniciada: hora }); } catch { /* sigue abajo */ } }
    }
    if (key) (hora ? sincronizar() : ver(key)).finally(() => setListo(true)); else setListo(true);
  }, [llave, inicioKey, vistaKey, ver, sincronizar]);

  useEffect(() => {
    if (!pendiente) return;
    const t = setInterval(sincronizar, 15000);
    const alVolver = () => { if (document.visibilityState === "visible") sincronizar(); };
    window.addEventListener("online", sincronizar);
    document.addEventListener("visibilitychange", alVolver);
    return () => { clearInterval(t); window.removeEventListener("online", sincronizar); document.removeEventListener("visibilitychange", alVolver); };
  }, [pendiente, sincronizar]);

  async function abrir() {
    setBusy(true); setErr(null);
    try {
      const { key } = await post<{ key: string }>(`/visit-pass/${encodeURIComponent(token)}/claim`);
      guardar(llave, key);
      await ver(key);
    } catch (e) { setErr(e instanceof Error ? e.message : "Error"); }
    finally { setBusy(false); }
  }
  /** Antes de iniciar: confirma que está en el domicilio y, si toca, lo manda a tomarse la selfie con Didit (regresa a esta misma página). */
  async function verificarLlegada() {
    setBusy(true); setErr(null);
    try {
      let l = v?.llegada;
      if (l?.requiere_pin && l.pin !== "ok") {
        if (pin.length !== 6) throw new Error("Escribe el PIN de 6 dígitos que te da quien te contrató.");
        const r0 = await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/pin`, { key: leer(llave) ?? "", pin });
        mostrar(r0); setPin(""); l = r0.llegada;
        if (!falta(l)) return;  // con el PIN ya está todo: el botón pasa a "Iniciar trabajo"
      }
      const pos = l && l.requiere_cerca && l.cerca !== "ok" ? await ubicacion() : null;
      const r = await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/arrive`, { key: leer(llave) ?? "", lat: pos?.lat ?? null, lng: pos?.lng ?? null, accuracy: pos?.accuracy ?? null });
      mostrar(r);
      if (r.verificar_url) window.location.href = r.verificar_url;
    } catch (e) {
      setErr(e instanceof SinSenal ? "Necesitas señal o Wi-Fi para verificar tu llegada." : e instanceof Error ? e.message : "Error");
    } finally { setBusy(false); }
  }
  async function iniciar() {
    const l = v?.llegada;
    if (falta(l)) return verificarLlegada();
    setBusy(true); setErr(null);
    const toque = new Date().toISOString();
    try { mostrar(await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/start`, { key: leer(llave) ?? "", started_at: toque })); }
    catch (e) {
      if (e instanceof SinSenal && v && !(v.llegada?.requiere_cerca || v.llegada?.requiere_cara || v.llegada?.requiere_pin)) {
        // Sin señal: la hora del toque queda guardada y se avisa sola cuando vuelva la conexión. (Si se pide verificar la llegada, se necesita señal.)
        guardar(inicioKey, toque); setPendiente(toque); setV({ ...v, iniciada: toque });
      } else setErr(e instanceof SinSenal ? "Necesitas señal o Wi-Fi para verificar tu llegada." : e instanceof Error ? e.message : "Error");
    }
    finally { setBusy(false); }
  }

  // Al volver de la selfie, Didit avisa a nuestro servidor en unos segundos: mientras tanto se revisa solo.
  const esperandoSelfie = v?.llegada?.cara === "enviada" && !v.iniciada;
  useEffect(() => {
    if (!esperandoSelfie) return;
    const t = setInterval(() => { const k = leer(llave); if (k) ver(k); }, 4000);
    return () => clearInterval(t);
  }, [esperandoSelfie, llave, ver]);

  if (!listo) return <Shell title="Visita"><p className="text-muted">Un momento…</p></Shell>;
  if (!v) return (
    <Shell title="Visita con NidoGuard">
      <Card>
        <p className="text-[15px] font-extrabold text-ink">Te mandaron una visita a domicilio.</p>
        <p className="mt-1 text-[13.5px] leading-snug text-muted">Al abrirla ves el equipo y el fallo para empezar el trabajo. Solo se puede abrir una vez, en este teléfono.</p>
        <p className="mt-2 text-[13px] leading-snug text-muted"><b>Ábrela ahora, con señal o Wi-Fi, antes de llegar.</b> Se queda guardada en tu teléfono y después funciona aunque no haya señal.</p>
        <button type="button" className="btn mt-4 w-full" disabled={busy} onClick={abrir}>{busy ? "Abriendo…" : "Ver la visita"}</button>
        <ErrorNote text={err} />
      </Card>
    </Shell>
  );
  const equipo = [v.marca, v.modelo].filter(Boolean).join(" ");
  return (
    <Shell title={v.equipo}>
      {(offline || pendiente) && (
        <p role="status" className="mb-3 rounded-2xl bg-white/70 px-3 py-2 text-[13px] leading-snug text-ink">
          {pendiente ? "Sin señal: guardamos la hora en que iniciaste y la enviaremos en cuanto haya conexión. Puedes trabajar con calma." : "Sin señal: te mostramos lo último que guardamos en tu teléfono."}
        </p>
      )}
      <Card>
        {equipo && <p className="text-[15px] font-extrabold text-ink">{equipo}</p>}
        {v.starts_at && <p className="mt-0.5 text-[13px] text-muted">{longDay(v.starts_at)}, {hourRange(v.starts_at, v.ends_at)}</p>}
        {(v.falla || v.trabajo) && <p className="mt-3 border-t border-navy/10 pt-3 text-[14px] leading-relaxed"><b>El cliente reporta:</b> {v.falla ?? v.trabajo}</p>}
        {v.acceso && <p className="mt-3 text-[14px] leading-relaxed"><b>Cómo entrar:</b> {v.acceso}</p>}
        {v.servicios_previos.length > 0 && (
          <div className="mt-3 border-t border-navy/10 pt-3">
            <p className="text-[13px] font-extrabold">Servicios anteriores</p>
            {v.servicios_previos.map((s, i) => <p key={i} className="mt-1 text-[13px] text-muted">{s.fecha} · {s.servicio ?? "Servicio"}</p>)}
          </div>
        )}
      </Card>
      {v.iniciada ? (
        <Card className="mt-4"><p className="flex items-center gap-2 text-[14.5px] font-extrabold"><Icon name="check" size={19} stroke={2.4} />Trabajo iniciado a las {new Date(v.iniciada).toLocaleTimeString("es-MX", { hour: "numeric", minute: "2-digit" })}</p>
          <p className="mt-1 text-[13px] text-muted">Cuando termines, avísale a quien te contrató. Puedes cerrar esta página.</p></Card>
      ) : (
        <>
          {v.llegada && (v.llegada.requiere_cerca || v.llegada.requiere_cara || v.llegada.requiere_pin) && <Llegando l={v.llegada} pin={pin} setPin={setPin} />}
          <button type="button" className="btn mt-4 w-full" disabled={busy || (v.llegada?.intentos_agotados ?? false) || (v.llegada?.pin_intentos_agotados ?? false)} onClick={iniciar}>
            <Icon name="check" size={19} stroke={2.4} />
            {busy ? "Un momento…" : boton(v.llegada)}
          </button>
        </>
      )}
      <ErrorNote text={err} />
      <p className="mt-3 text-center text-[12px] leading-snug text-muted">Por su privacidad, la dirección y el teléfono del cliente no aparecen aquí.</p>
    </Shell>
  );
}
