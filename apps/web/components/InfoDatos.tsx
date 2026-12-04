"use client";
import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/Icon";

/** Icono de info: muestra, en corto, quién ve qué de tus datos. Reemplaza a la pantalla "Quién ve mis datos". */
export function InfoDatos({ className = "" }: { className?: string }) {
  const [abierto, setAbierto] = useState(false);
  const cerrar = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (!abierto) return;
    cerrar.current?.focus();
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setAbierto(false); };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [abierto]);
  return (
    <>
      <button type="button" onClick={() => setAbierto(true)} aria-label="Quién ve mis datos" aria-haspopup="dialog"
        className={`g grid h-11 w-11 flex-none place-items-center rounded-full text-navy ${className}`}><Icon name="info" size={20} stroke={2.2} /></button>
      {abierto && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-[rgba(24,59,86,.35)] p-3 sm:items-center" onClick={() => setAbierto(false)}>
          <div role="dialog" aria-modal="true" aria-labelledby="info-datos-titulo" onClick={(e) => e.stopPropagation()}
            className="w-full max-w-md rounded-[28px] bg-[#F6F2EC] p-5 shadow-2xl">
            <div className="flex items-start justify-between gap-3">
              <h2 id="info-datos-titulo" className="text-[18px] font-extrabold">Quién ve mis datos</h2>
              <button ref={cerrar} type="button" onClick={() => setAbierto(false)} aria-label="Cerrar" className="grid h-11 w-11 flex-none place-items-center rounded-full text-navy"><Icon name="x" size={20} stroke={2.4} /></button>
            </div>
            <ul className="mt-1 flex flex-col gap-3 text-[14px] leading-snug">
              <li><b>Técnicos:</b> antes de que elijas, solo ven tu colonia y qué equipo es. Al confirmar la visita reciben tu dirección y tu nombre de pila. Tu teléfono, solo si lo permites en cada cita.</li>
              <li><b>Fabricante:</b> solo si agendas con él. Ves sus datos antes de autorizar.</li>
              <li><b>NidoGuard:</b> guarda tus datos para ayudarte a pedir servicios y no los vende. El servicio se paga directo al técnico.</li>
            </ul>
          </div>
        </div>
      )}
    </>
  );
}
