"use client";
import { useState } from "react";
import { Icon } from "@/components/Icon";
import { ErrorNote } from "@/components/Shell";
import { useApi } from "@/lib/api";
import { passText, passWhatsApp } from "@/lib/servicios";

type Pase = { url: string; qr: string; expires_at: string; pin?: string };

/** La persona crea un enlace de un solo uso para que el técnico vea el equipo e inicie el trabajo. Lo que se comparte es una URL. */
export function PaseDeVisita({ appointmentId, state, startedAt, tecnico, arrival = null, onChanged }: {
  appointmentId: string; state: "sin_abrir" | "abierto" | "iniciada" | null; startedAt: string | null; tecnico: string | null;
  arrival?: { cerca: boolean | null; cara: boolean | null } | null; onChanged?: () => void;
}) {
  const api = useApi();
  const [pase, setPase] = useState<Pase | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [copiado, setCopiado] = useState(false);
  const [pin, setPin] = useState<string | null>(null);
  const nombre = tecnico ?? "El técnico";
  const pinVisible = pin;

  async function llego() {
    setBusy(true); setErr(null);
    try { await api(`/appointments/${appointmentId}/start-manual`, { method: "POST" }); onChanged?.(); }
    catch (e) { setErr(e instanceof Error ? e.message : "No pudimos iniciar la visita. Inténtalo de nuevo."); }
    finally { setBusy(false); }
  }

  async function crear() {
    setBusy(true); setErr(null);
    try { const nuevo = await api<Pase>(`/appointments/${appointmentId}/visit-pass`, { method: "POST" }); setPase(nuevo); setPin(nuevo.pin ?? null); onChanged?.(); }
    catch (e) { setErr(e instanceof Error ? e.message : "No pudimos crear el enlace. Inténtalo de nuevo."); }
    finally { setBusy(false); }
  }
  async function mostrarPin() {
    setBusy(true); setErr(null);
    try { setPin((await api<{ pin: string }>(`/appointments/${appointmentId}/visit-pass/pin`)).pin); }
    catch (e) { setErr(e instanceof Error ? e.message : "No pudimos mostrar el PIN. Inténtalo de nuevo."); }
    finally { setBusy(false); }
  }
  async function copiar() {
    if (!pase) return;
    try { await navigator.clipboard.writeText(pase.url); setCopiado(true); setTimeout(() => setCopiado(false), 2500); }
    catch { setErr("No pudimos copiar. Mantén presionado el enlace para copiarlo."); }
  }
  async function compartir() {
    if (!pase) return;
    if (typeof navigator !== "undefined" && "share" in navigator) {
      try { await navigator.share({ title: "Visita con NidoGuard", text: passText(pase.url) }); return; } catch { /* canceló: no pasa nada */ }
    }
    window.open(passWhatsApp(pase.url), "_blank", "noopener");
  }

  if (state === "iniciada") {
    const verificada = [arrival?.cerca === true && "estaba en el domicilio", arrival?.cara === true && "verificó su identidad con una selfie"].filter(Boolean) as string[];
    return (
      <div className="g mt-4 rounded-[26px] p-4">
        <p className="flex items-center gap-2 text-[14.5px] font-extrabold"><Icon name="check" size={19} stroke={2.4} />{nombre} inició el trabajo{startedAt ? ` a las ${new Date(startedAt).toLocaleTimeString("es-MX", { hour: "numeric", minute: "2-digit" })}` : ""}</p>
        {verificada.length > 0 && <p className="mt-1 text-[13px] leading-snug text-muted">Antes de empezar, {verificada.join(" y ")}.</p>}
      </div>
    );
  }
  return (
    <div className="g mt-4 rounded-[26px] p-4">
      <p className="text-[15px] font-extrabold">Pase de visita</p>
      <p className="mt-1 text-[13px] leading-snug text-muted">Mándale este enlace al técnico. Al abrirlo ve el equipo y el fallo, sin tu dirección ni tu teléfono. Al llegar{arrival ? " confirma que está en el domicilio, se toma una selfie para comprobar que es quien se verificó," : ""} te pide el PIN de la visita, que tú le das en persona, y toca "Iniciar trabajo". Solo lo puede abrir una persona, una vez. Pídele que lo abra antes de llegar, con señal: así le funciona aunque en tu casa no haya.</p>
      {state === "abierto" && !pase && <p className="mt-2 text-[13px] font-bold">{nombre} ya abrió el enlace en su teléfono.</p>}
      {!pase ? (
        <button type="button" className="btn mt-3 w-full" disabled={busy} onClick={crear}>
          <Icon name="nav" size={19} />{busy ? "Creando…" : state ? "Crear un enlace nuevo" : "Crear enlace para el técnico"}
        </button>
      ) : (
        <div className="mt-3">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={pase.qr} alt="QR de la visita para que el técnico lo escanee" className="mx-auto h-40 w-40 rounded-2xl bg-white p-2" />
          <p className="mt-2 break-all rounded-2xl bg-white/70 px-3 py-2 text-center text-[12.5px] text-ink">{pase.url}</p>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <button type="button" className="btn" onClick={compartir}><Icon name="nav" size={19} />Compartir</button>
            <button type="button" className="btn btn-ghost" onClick={copiar}><Icon name="copy" size={19} />{copiado ? "Copiado" : "Copiar enlace"}</button>
          </div>
          <p className="mt-2 text-[12px] leading-snug text-muted">Si lo mandas a la persona equivocada, crea otro: el anterior deja de servir. También puedes enseñarle el código QR en persona.</p>
          <button type="button" className="mt-2 w-full text-center text-[13px] font-bold text-navy underline" disabled={busy} onClick={crear}>Crear un enlace nuevo</button>
        </div>
      )}
      {(state || pase) && (  // `state` viene de la solicitud y no se refresca al crear el enlace: por eso también cuenta `pase`
        <div className="mt-3 border-t border-navy/10 pt-3">
          {pinVisible ? (
            <>
              <p className="text-[12.5px] leading-snug text-muted">PIN de la visita. Dáselo al técnico cuando llegue, en persona. Si te lo pide por mensaje, no se lo mandes.</p>
              <p aria-label={`PIN de la visita: ${pinVisible.split("").join(" ")}`} className="mt-1 text-center text-[34px] font-extrabold tracking-[0.3em] text-navy">{pinVisible}</p>
              <button type="button" className="mt-1 w-full text-center text-[13px] font-bold text-navy underline" onClick={() => setPin(null)}>Ocultar PIN</button>
            </>
          ) : (
            <button type="button" className="btn btn-ghost w-full" disabled={busy} onClick={mostrarPin}><Icon name="shieldok" size={19} />Mostrar PIN de la visita</button>
          )}
        </div>
      )}
      <div className="mt-3 border-t border-navy/10 pt-3">
        <p className="text-[12.5px] leading-snug text-muted">¿El técnico no tiene señal o no pudo abrir el enlace?</p>
        <button type="button" className="mt-1 w-full text-center text-[13px] font-bold text-navy underline" disabled={busy} onClick={llego}>Ya llegó el técnico, iniciar la visita</button>
      </div>
      <ErrorNote text={err} />
    </div>
  );
}
