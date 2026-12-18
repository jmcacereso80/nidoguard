"use client";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { esSafariIphone, puedeMostrar } from "@/lib/instalar";

type EventoInstalar = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: "accepted" | "dismissed" }> };
const CLAVE = "ng:instalar:descartada";

function leerDescartada(): number | null {
  try { const v = localStorage.getItem(CLAVE); return v ? Number(v) : null; } catch { return null; }
}

/** Fila de Mi cuenta para agregar Porfa a la pantalla de inicio del teléfono. Se oculta si ya está instalada. */
export function InstalarFila() {
  const [evento, setEvento] = useState<EventoInstalar | null>(null);
  const [iphone, setIphone] = useState(false);
  const [visible, setVisible] = useState(false);
  const [abierto, setAbierto] = useState(false);

  useEffect(() => {
    const instalada = window.matchMedia("(display-mode: standalone)").matches || (navigator as Navigator & { standalone?: boolean }).standalone === true;
    if (instalada) return;
    setIphone(esSafariIphone(navigator.userAgent, navigator.maxTouchPoints));
    setVisible(true);
    const alOfrecer = (e: Event) => { e.preventDefault(); setEvento(e as EventoInstalar); };
    const alInstalar = () => setVisible(false);
    window.addEventListener("beforeinstallprompt", alOfrecer);
    window.addEventListener("appinstalled", alInstalar);
    return () => { window.removeEventListener("beforeinstallprompt", alOfrecer); window.removeEventListener("appinstalled", alInstalar); };
  }, []);

  if (!visible) return null;
  const tocar = async () => {
    if (evento) { await evento.prompt(); const { outcome } = await evento.userChoice; if (outcome === "accepted") setVisible(false); return; }
    setAbierto(true);
  };
  return (
    <>
      <button type="button" onClick={tocar} className="flex w-full items-center gap-3 px-4 py-3.5 text-left">
        <span aria-hidden="true" className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name="plus" size={20} /></span>
        <span className="min-w-0 flex-1"><span className="block text-[16px] font-bold">Agregar Porfa a mi inicio</span><span className="block text-[13px] text-[#4A5B73]">La abres como cualquier app</span></span>
        <Icon name="chevron" size={18} />
      </button>
      {abierto && (
        <div className="fixed inset-0 z-50 flex items-end bg-[#12263F]/40" role="dialog" aria-modal="true" aria-label="Agregar a la pantalla de inicio" onClick={() => setAbierto(false)}>
          <div className="mx-auto w-full max-w-md rounded-t-[28px] bg-[#FBFCFE] px-5 pb-8 pt-6 text-[#12263F]" onClick={(e) => e.stopPropagation()}>
            <h2 className="text-[24px] font-bold leading-tight">Agrega Porfa a tu inicio</h2>
            <p className="mt-1 text-[15px] text-[#4A5B73]">La abres como cualquier app y siempre carga la última versión.</p>
            {iphone ? (
              <ol className="mt-4 list-decimal space-y-2 pl-5 text-[16px]">
                <li>Toca <b>Compartir</b> <Icon name="share" size={16} stroke={2.2} /> abajo en Safari.</li>
                <li>Elige <b>Agregar a pantalla de inicio</b>.</li>
                <li>Toca <b>Agregar</b> y ábrela desde el ícono nuevo.</li>
              </ol>
            ) : (
              <ol className="mt-4 list-decimal space-y-2 pl-5 text-[16px]">
                <li>Abre <b>app.holaporfa.app</b> en Safari (iPhone) o en Chrome (Android).</li>
                <li>iPhone: <b>Compartir</b> y luego <b>Agregar a pantalla de inicio</b>. Android: menú ⋮ y luego <b>Instalar app</b>.</li>
              </ol>
            )}
            <button type="button" className="mt-5 h-12 w-full rounded-full bg-[#2B4BF2] text-[16px] font-bold text-[#F5F7FC]" onClick={() => setAbierto(false)}>Entendido</button>
          </div>
        </div>
      )}
    </>
  );
}

/** Invita a instalar Porfa en la pantalla de inicio. Se oculta si ya esta instalada o si la persona la descarto hace poco. */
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
      <img src="/icons/icon-192.png?v=2" alt="" width={48} height={48} className="h-12 w-12 flex-none rounded-[14px] shadow-[0_6px_14px_rgba(18,38,63,.25)]" />
      <div className="min-w-0 flex-1 text-[13.5px] leading-snug">
        <p className="text-[15px] font-extrabold">Instala Porfa</p>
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
