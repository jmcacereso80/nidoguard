"use client";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { ApiError, useApi } from "@/lib/api";
import { Summary, costoSolicitud, creditos, pesos } from "@/lib/billing";

export function useSaldo() {
  const api = useApi();
  return useQuery({ queryKey: ["billing"], queryFn: () => api<Summary>("/billing/summary") });
}

/** Dice cuántos créditos usa la solicitud, cuántos tiene la persona y, si faltan, lleva a recargar. Sin cobro activo no estorba. */
export function CostoCreditos({ meta, saldo }: { meta: number; saldo: Summary | undefined }) {
  const api = useApi();
  const qc = useQueryClient();
  const regalo = useMutation({ mutationFn: () => api("/billing/gift", { method: "POST" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["billing"] }) });
  if (!saldo) return null;
  const c = costoSolicitud(saldo, meta);
  if (!c.cobra) return <p className="mx-1 mt-3 text-[12.5px] leading-snug text-muted">Por ahora tus cotizaciones no usan créditos.</p>;
  return (
    <div className="g mt-4 rounded-[22px] p-3.5" style={c.faltan > 0 ? { background: "rgba(255,166,131,.16)" } : undefined}>
      <div className="flex items-start gap-2.5">
        <span className="mt-px text-[#12263F]"><Icon name="wallet" size={19} stroke={2.2} /></span>
        <div className="min-w-0 flex-1 text-[13.5px] leading-snug">
          <p className="font-extrabold">{c.mensaje}</p>
          <p className="mt-0.5 text-muted">Los créditos se usan cuando recibes tus cotizaciones, aunque después decidas no contratar a ningún técnico. Con eso también queda cubierto agendar la visita. Si ningún técnico cotiza, vuelven a tu saldo.</p>
          <p className="mt-1 font-bold">Tu saldo: {creditos(saldo.balance.total)}{c.faltan === 0 ? ` · te quedarían ${creditos(saldo.balance.total - c.creditos)}` : ""}</p>
          {c.faltan > 0 && saldo.balance.total === 0 && saldo.balance.regalo === 0 && (
            <button onClick={() => regalo.mutate()} disabled={regalo.isPending} className="mt-2 mr-2 inline-flex min-h-11 items-center rounded-full bg-[#2B4BF2] px-4 text-[14px] font-extrabold text-white">Usar mi cotización de regalo</button>
          )}
          <ErrorNote text={(regalo.error as ApiError | null)?.message ?? null} />
          {c.faltan > 0 && <Link href="/saldo/recargar" className="mt-2 inline-flex min-h-11 items-center rounded-full bg-[#2B4BF2] px-4 text-[14px] font-extrabold text-white">Recargar {creditos(c.recargaSugerida)} · {pesos(c.recargaSugerida * saldo.credit_price)}</Link>}
        </div>
      </div>
    </div>
  );
}
