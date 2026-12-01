"use client";
import { useEffect, useState } from "react";
import { Shell, Card, ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { PushAsk, PushToggle } from "@/components/PushAsk";
import { useApi } from "@/lib/api";

type Prefs = { recordatorios: boolean; comercial: boolean };

function Opcion({ titulo, texto, valor, onChange, disabled }: { titulo: string; texto: string; valor: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <label className="flex min-h-14 items-start gap-3 py-3">
      <span className="flex-1"><span className="block text-[15px] font-extrabold">{titulo}</span><span className="block text-[12.5px] leading-snug text-muted">{texto}</span></span>
      <input type="checkbox" role="switch" checked={valor} disabled={disabled} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 h-7 w-7 flex-none accent-[#183B56]" />
    </label>
  );
}

export default function Avisos() {
  const api = useApi();
  const [p, setP] = useState<Prefs | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => { api<Prefs>("/me/email-preferences").then(setP).catch((e) => setErr(e instanceof Error ? e.message : "Error")); }, [api]);

  async function cambiar(cambio: Partial<Prefs>) {
    const antes = p;
    setP((x) => (x ? { ...x, ...cambio } : x)); setErr(null);
    try { setP(await api<Prefs>("/me/email-preferences", { method: "PUT", body: JSON.stringify(cambio) })); }
    catch (e) { setP(antes); setErr(e instanceof Error ? e.message : "No pudimos guardar el cambio."); }
  }

  return (
    <Shell title="Avisos por correo" subtitle="Elige cuáles quieres recibir" back="/hogar">
      <PushAsk motivo="en este dispositivo" />
      <div className="mb-2 flex justify-center"><PushToggle /></div>
      <Card>
        <p className="flex items-center gap-2 text-[15px] font-extrabold"><Icon name="lock" size={18} stroke={2.4} />Siempre te los mandamos</p>
        <p className="mt-1 text-[13px] leading-snug text-muted">Las cotizaciones, la confirmación de tus visitas, los recordatorios de tu cita y lo de tu cuenta. Son parte de lo que pediste y no se pueden apagar.</p>
      </Card>
      <Card className="mt-3 divide-y divide-[rgba(24,59,86,.08)] !py-2">
        <Opcion titulo="Recordatorios" texto="Equipos por confirmar, garantías por vencer y el resumen semanal de cuidados." valor={p?.recordatorios ?? true} disabled={!p} onChange={(v) => cambiar({ recordatorios: v })} />
        <Opcion titulo="Novedades y ofertas" texto="Etiquetas, planes y noticias de NidoGuard. Pocas, y solo cuando sirven." valor={p?.comercial ?? true} disabled={!p} onChange={(v) => cambiar({ comercial: v })} />
      </Card>
      <ErrorNote text={err} />
    </Shell>
  );
}
