"use client";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { esSafariIphone, puedeMostrar } from "@/lib/instalar";

type EventoInstalar = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: "accepted" | "dismissed" }> };
const CLAVE = "ng:instalar:descartada";

function leerDescartada(): number | null {
  try { const v = localStorage.getItem(CLAVE); return v ? Number(v) : null; } catch { return null; }
}

/** Invita a instalar NidoGuard en la pantalla de inicio. Se oculta si ya esta instalada o si la persona la descarto hace poco. */
export function InstalarApp() {
  const [evento, setEvento] = useState<EventoInstalar | null>(null);
  const [iphone, setIphone] = useState(false);
  const [oculta, setOculta] = useState(true);

  useEffect(() => {
    const instalada = window.matchMedia("(display-mode: standalone)").matches || (navigator as Navigator & { standalone?: boolean }).standalone === true;
    if (instalada || !puedeMostrar(leerDescartada())) return;
    setIphone(esSafariIphone(navigator.userAgent, navigator.maxTouchPoints));
    setOculta(false);
    const alOfrecer = (e: Event) => { e.preventDefault(); setEvento(e as EventoInstalar); };
    const alInstalar = () => setOculta(true);
    window.addEventListener("beforeinstallprompt", alOfrecer);
    window.addEventListener("appinstalled", alInstalar);
    return () => { window.removeEventListener("beforeinstallprompt", alOfrecer); window.removeEventListener("appinstalled", alInstalar); };
  }, []);

  // Sin boton nativo (Android/PC) y sin ser Safari de iPhone, no hay nada que ofrecer.
  if (oculta || (!evento && !iphone)) return null;

  const descartar = () => { try { localStorage.setItem(CLAVE, String(Date.now())); } catch {} setOculta(true); };
  const instalar = async () => {
    if (!evento) return;
    await evento.prompt();
    const { outcome } = await evento.userChoice;
    if (outcome === "dismissed") descartar(); else setOculta(true);
  };

  return (
    <div className="g mt-4 flex items-start gap-3 rounded-[24px] p-3.5">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/icons/icon-192.png?v=2" alt="" width={48} height={48} className="h-12 w-12 flex-none rounded-[14px] shadow-[0_6px_14px_rgba(24,59,86,.25)]" />
      <div className="min-w-0 flex-1 text-[13.5px] leading-snug">
        <p className="text-[15px] font-extrabold">Instala NidoGuard</p>
        {evento ? (<>
          <p className="mt-0.5 text-muted">Ábrela desde tu pantalla de inicio, como cualquier app. Siempre se abre con la última versión.</p>
          <button onClick={instalar} className="btn mt-2 !min-h-11 !px-4 !text-[14px]">Instalar app</button>
        </>) : (
          <ol className="mt-1 list-decimal space-y-0.5 pl-4 text-muted">
            <li>Toca <b className="text-ink">Compartir</b> <Icon name="share" size={14} stroke={2.2} /> abajo en Safari.</li>
            <li>Elige <b className="text-ink">Agregar a pantalla de inicio</b>.</li>
            <li>Ábrela desde el ícono nuevo.</li>
          </ol>
        )}
      </div>
      <button onClick={descartar} aria-label="Ahora no" className="grid h-11 w-11 flex-none place-items-center rounded-full text-muted"><Icon name="x" size={18} stroke={2.4} /></button>
    </div>
  );
}
