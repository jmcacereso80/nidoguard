"use client";
import { use, useCallback, useEffect, useState } from "react";
import { Shell, Card, ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { API_URL } from "@/lib/api";
import { hourRange, longDay } from "@/lib/servicios";

type Vista = {
  equipo: string; marca: string | null; modelo: string | null; falla: string | null; trabajo: string | null; acceso: string | null;
  starts_at: string | null; ends_at: string | null; iniciada: string | null; servicios_previos: { servicio: string | null; fecha: string }[];
};

async function post<T>(path: string, body?: object): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body ?? {}) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos abrir la visita. Inténtalo de nuevo.");
  return data as T;
}

/** Pase de visita: sin sesión. El enlace se abre una vez; el navegador guarda la clave para poder recargar. Abrir = botón (POST), nunca solo cargar la página. */
export default function Pase({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const llave = `ng-pase-${token}`;
  const [v, setV] = useState<Vista | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [listo, setListo] = useState(false); // ya revisamos si este teléfono tenía la clave

  const ver = useCallback(async (key: string) => {
    try { setV(await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/view`, { key })); setErr(null); }
    catch (e) { setErr(e instanceof Error ? e.message : "Error"); }
  }, [token]);

  useEffect(() => {
    let key: string | null = null;
    try { key = localStorage.getItem(llave); } catch { /* sin almacenamiento: tendrá que abrirlo de nuevo */ }
    if (key) ver(key).finally(() => setListo(true)); else setListo(true);
  }, [llave, ver]);

  async function abrir() {
    setBusy(true); setErr(null);
    try {
      const { key } = await post<{ key: string }>(`/visit-pass/${encodeURIComponent(token)}/claim`);
      try { localStorage.setItem(llave, key); } catch { /* se queda en memoria */ }
      await ver(key);
    } catch (e) { setErr(e instanceof Error ? e.message : "Error"); }
    finally { setBusy(false); }
  }
  async function iniciar() {
    setBusy(true); setErr(null);
    try { setV(await post<Vista>(`/visit-pass/${encodeURIComponent(token)}/start`, { key: localStorage.getItem(llave) ?? "" })); }
    catch (e) { setErr(e instanceof Error ? e.message : "Error"); }
    finally { setBusy(false); }
  }

  if (!listo) return <Shell title="Visita"><p className="text-muted">Un momento…</p></Shell>;
  if (!v) return (
    <Shell title="Visita con NidoGuard">
      <Card>
        <p className="text-[15px] font-extrabold text-ink">Te mandaron una visita a domicilio.</p>
        <p className="mt-1 text-[13.5px] leading-snug text-muted">Al abrirla ves el equipo y el fallo para empezar el trabajo. Solo se puede abrir una vez, en este teléfono.</p>
        <button type="button" className="btn mt-4 w-full" disabled={busy} onClick={abrir}>{busy ? "Abriendo…" : "Ver la visita"}</button>
        <ErrorNote text={err} />
      </Card>
    </Shell>
  );
  const equipo = [v.marca, v.modelo].filter(Boolean).join(" ");
  return (
    <Shell title={v.equipo}>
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
        <button type="button" className="btn mt-4 w-full" disabled={busy} onClick={iniciar}><Icon name="check" size={19} stroke={2.4} />{busy ? "Iniciando…" : "Iniciar trabajo"}</button>
      )}
      <ErrorNote text={err} />
      <p className="mt-3 text-center text-[12px] leading-snug text-muted">Por su privacidad, la dirección y el teléfono del cliente no aparecen aquí.</p>
    </Shell>
  );
}
