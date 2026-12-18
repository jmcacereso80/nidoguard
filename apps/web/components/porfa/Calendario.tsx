"use client";
import { useAuth } from "@clerk/nextjs";
import { useState } from "react";
import { Icon } from "@/components/Icon";
import { API_URL } from "@/lib/api";
import { CitaCal, enlaceGoogle, enlaceOutlook } from "@/lib/calendario";
import { diaLargo, hora } from "@/lib/porfa";

/** Hoja para agregar la cita al calendario: Google, Outlook o el de iPhone (.ics). */
export function CalendarioHoja({ cita, onClose }: { cita: CitaCal; onClose: () => void }) {
  const { getToken } = useAuth();
  const [error, setError] = useState<string | null>(null);

  async function bajarIcs() {
    setError(null);
    const token = await getToken();
    const r = await fetch(`${API_URL}/encargos/${cita.id}/ics`, { headers: token ? { Authorization: `Bearer ${token}` } : {} });
    if (!r.ok) { setError("No pude preparar el archivo. Inténtalo de nuevo."); return; }
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a"); a.href = url; a.download = "porfa.ics"; a.click(); URL.revokeObjectURL(url);
  }

  const op = "flex w-full items-center gap-3 rounded-2xl border border-[#12263F]/10 bg-white px-4 py-3 text-left active:scale-[.99]";
  return (
    <div className="fixed inset-0 z-[60] flex items-end bg-[#12263F]/40" role="dialog" aria-modal="true" aria-label="Agregar a tu calendario" onClick={onClose}>
      <div className="mx-auto w-full max-w-md rounded-t-[28px] bg-[#FBFCFE] px-5 pb-8 pt-5" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-[24px] font-bold leading-tight">Agregar a tu calendario</h2>
        <p className="mt-1 text-[14px] text-[#4A5B73]">{cita.titulo}, <span className="capitalize">{diaLargo(cita.inicio)}</span> a las {hora(cita.inicio)}{cita.lugar ? `. ${cita.lugar}` : ""}.</p>
        <div className="mt-4 flex flex-col gap-2.5">
          <a className={op} href={enlaceGoogle(cita)} target="_blank" rel="noreferrer" onClick={onClose}>
            <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name="calendar" size={20} /></span>
            <span><b className="block text-[16px]">Google Calendar</b><span className="text-[13px] text-[#4A5B73]">Se abre en tu cuenta de Google</span></span>
          </a>
          <a className={op} href={enlaceOutlook(cita)} target="_blank" rel="noreferrer" onClick={onClose}>
            <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name="calendar" size={20} /></span>
            <span><b className="block text-[16px]">Outlook</b><span className="text-[13px] text-[#4A5B73]">Se abre en tu cuenta de Microsoft</span></span>
          </a>
          <button type="button" className={op} onClick={bajarIcs}>
            <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name="calendar" size={20} /></span>
            <span><b className="block text-[16px]">Calendario de iPhone</b><span className="text-[13px] text-[#4A5B73]">Descarga la cita y tócala para guardarla</span></span>
          </button>
        </div>
        {error && <p role="alert" className="mt-3 text-[14px] font-semibold text-[#C4302B]">{error}</p>}
        <p className="mt-4 text-center text-[14px] text-[#4A5B73]">Aunque no la agregues, te la recuerdo aquí en la app.</p>
        <button type="button" className="mt-2 h-11 w-full text-[15px] font-bold text-[#4A5B73]" onClick={onClose}>Ahorita no</button>
      </div>
    </div>
  );
}
