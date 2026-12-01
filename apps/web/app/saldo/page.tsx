"use client";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Shell, ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { Chip, Label, Note } from "@/components/servicios/ui";
import { ApiError, useApi } from "@/lib/api";
import { MOV_LABEL, Summary, creditos, fechaCorta } from "@/lib/billing";

export default function Saldo() {
  const api = useApi();
  const q = useQuery({ queryKey: ["billing"], queryFn: () => api<Summary>("/billing/summary") });
  const portal = useMutation({ mutationFn: () => api<{ url: string }>("/billing/portal", { method: "POST" }), onSuccess: (r) => { window.location.href = r.url; } });
  const regalo = useMutation({ mutationFn: () => api("/billing/gift", { method: "POST" }), onSuccess: () => q.refetch() });
  const s = q.data;
  if (!s) return <Shell title="Plan y saldo" back="/hogar" nav="inicio"><p className="text-sm text-muted">Cargando…</p></Shell>;
  const err = (portal.error ?? regalo.error) as ApiError | null;
  const de = (n: number, max: number) => `${n} de ${max}`;
  return (
    <Shell title="Plan y saldo" subtitle="Tus créditos y lo que incluye tu plan" back="/hogar" nav="inicio">
      <section className="gs rounded-[30px] p-[18px]">
        <p className="text-[13px] font-bold text-muted">Tu saldo</p>
        <p className="text-[44px] font-extrabold leading-none tracking-tight">{s.balance.total}<span className="ml-2 text-[16px] font-bold text-muted">{s.balance.total === 1 ? "crédito" : "créditos"}</span></p>
        <p className="mt-1.5 text-[13px] text-muted">1 crédito = 1 cotización recibida. Si un técnico no contesta, te lo devolvemos.</p>
        {s.balance.vence_primero && s.balance.total > 0 && <p className="mt-1 text-[12.5px] text-muted">Los primeros vencen el {fechaCorta(s.balance.vence_primero)}.</p>}
        <Link href="/saldo/recargar" className="btn-primary mt-4 flex min-h-12 items-center justify-center rounded-full px-5 text-[15px] font-extrabold">Recargar créditos</Link>
        {s.balance.total === 0 && s.balance.regalo === 0 && (
          <button onClick={() => regalo.mutate()} disabled={regalo.isPending} className="mt-2.5 min-h-11 w-full rounded-full text-[14px] font-extrabold text-[#8F5A1F]">Reclamar mis 3 cotizaciones de regalo</button>
        )}
        <ErrorNote text={err?.message ?? null} />
      </section>

      {s.pending_oxxo.map((o) => (
        <a key={o.voucher_url} href={o.voucher_url} className="g mt-3 flex items-center gap-3 rounded-[26px] px-4 py-3.5">
          <span className="icon-tile"><Icon name="wallet" size={20} /></span>
          <span className="flex-1"><span className="block text-[15px] font-extrabold">Ficha de OXXO por pagar</span><span className="block text-[12.5px] text-muted">{creditos(o.quantity)}{o.expires_at ? ` · vence ${fechaCorta(o.expires_at)}` : ""}</span></span>
          <Icon name="chevron" size={18} stroke={2.4} />
        </a>
      ))}

      <Label>Tu plan</Label>
      <section className="g rounded-[26px] p-4">
        <div className="flex items-center gap-2"><h2 className="text-[20px] font-extrabold">{s.plan.name}</h2>
          {s.plan.status === "pago_pendiente" && <Chip tone="cobre" icon="info">Pago pendiente</Chip>}
          {s.plan.cancel_at_period_end && <Chip tone="gray">Termina pronto</Chip>}</div>
        {s.plan.renews_at && <p className="text-[13px] text-muted">{s.plan.cancel_at_period_end ? "Termina" : "Se renueva"} el {fechaCorta(s.plan.renews_at)}{s.plan.interval ? ` · pago ${s.plan.interval === "year" ? "anual" : "mensual"}` : ""}</p>}
        <ul className="mt-3 space-y-1.5 text-[14px] font-semibold">
          <li>Equipos: {de(s.usage.equipos, s.limits.equipos)}</li>
          <li>Direcciones: {de(s.usage.direcciones, s.limits.direcciones)}</li>
          <li>Hasta {s.limits.max_por_solicitud} cotizaciones por solicitud</li>
          <li>{s.limits.solicitudes_activas} {s.limits.solicitudes_activas === 1 ? "solicitud" : "solicitudes"} a la vez</li>
          {s.limits.creditos_por_ano > 0 && <li>{creditos(s.limits.creditos_por_ano)} incluidos al año</li>}
        </ul>
        <div className="mt-4 flex flex-wrap gap-2">
          <Link href="/plan" className="flex min-h-11 items-center rounded-full bg-[rgba(193,139,88,.24)] px-4 text-[14px] font-extrabold text-[#8F5A1F]">{s.plan.code === "free" ? "Ver planes" : "Cambiar de plan"}</Link>
          {s.plan.code !== "free" && <button onClick={() => portal.mutate()} className="min-h-11 rounded-full px-4 text-[14px] font-extrabold text-navy">Facturas y tarjeta</button>}
        </div>
      </section>

      <Label>Movimientos</Label>
      {s.movements.length === 0 ? <Note>Aquí verás tus recargas y cotizaciones.</Note> : (
        <ul className="g divide-y divide-[rgba(24,59,86,.08)] rounded-[26px]">
          {s.movements.map((m, i) => (
            <li key={i} className="flex items-center gap-3 px-4 py-3">
              <span className="flex-1"><span className="block text-[14.5px] font-extrabold">{MOV_LABEL[m.kind]}</span><span className="block text-[12.5px] text-muted">{fechaCorta(m.at)}</span></span>
              <span className={`text-[15px] font-extrabold ${m.delta > 0 ? "text-[#235A3B]" : ""}`}>{m.delta > 0 ? "+" : ""}{m.delta}</span>
            </li>
          ))}
        </ul>
      )}
      <Note>El servicio del técnico se paga directo a él. Aquí solo ves tus créditos.</Note>
    </Shell>
  );
}
