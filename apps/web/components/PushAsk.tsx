"use client";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { useApi } from "@/lib/api";
import { PushState, activarPush, apagarPush, estadoPush } from "@/lib/push";

/** Tarjeta para activar los avisos. Se muestra donde la persona los necesita (al pedir cotizaciones); si ya están activos no ocupa lugar. */
export function PushAsk({ motivo = "cuando lleguen las cotizaciones" }: { motivo?: string }) {
  const api = useApi();
  const [estado, setEstado] = useState<PushState | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { estadoPush().then(setEstado).catch(() => setEstado("no_soportado")); }, []);
  if (!estado || estado === "no_soportado" || estado === "activo") return null;

  const activar = async () => {
    setOcupado(true); setError(null);
    try { setEstado(await activarPush(api)); } catch { setError("No pudimos activar los avisos. Inténtalo de nuevo."); } finally { setOcupado(false); }
  };

  return (
    <div className="g mt-4 rounded-[22px] p-3.5">
      <div className="flex items-start gap-2.5">
        <span className="mt-px text-navy"><Icon name="bell" size={19} stroke={2.2} /></span>
        <div className="min-w-0 flex-1 text-[13.5px] leading-snug">
          <p className="font-extrabold">¿Te avisamos {motivo}?</p>
          {estado === "iphone_sin_instalar" && <p className="mt-0.5 text-muted">En iPhone, primero agrega Porfa a tu pantalla de inicio (Compartir → Agregar a pantalla de inicio) y ábrela desde ahí.</p>}
          {estado === "bloqueado" && <p className="mt-0.5 text-muted">Los avisos están bloqueados en este navegador. Actívalos en los ajustes del sitio y vuelve a intentar.</p>}
          {estado === "apagado" && (<>
            <p className="mt-0.5 text-muted">Solo te mandamos lo importante: cuando Porfa tenga respuesta, tus citas confirmadas y los recordatorios.</p>
            <button onClick={activar} disabled={ocupado} className="btn-primary mt-2 flex min-h-11 items-center rounded-full px-4 text-[14px] font-extrabold">{ocupado ? "Activando…" : "Activar avisos"}</button>
          </>)}
          {error && <p role="alert" className="mt-1.5 text-[12.5px] font-bold text-[#12263F]">{error}</p>}
        </div>
      </div>
    </div>
  );
}

export function PushToggle() {
  const api = useApi();
  const [estado, setEstado] = useState<PushState | null>(null);
  useEffect(() => { estadoPush().then(setEstado).catch(() => setEstado("no_soportado")); }, []);
  if (estado !== "activo") return null;
  return <button onClick={async () => setEstado(await apagarPush(api))} className="min-h-11 text-[13px] font-extrabold text-muted underline">Dejar de recibir avisos en este dispositivo</button>;
}
