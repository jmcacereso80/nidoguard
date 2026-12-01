"use client";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { Shell, ErrorNote } from "@/components/Shell";
import { Chip } from "@/components/servicios/ui";
import { ApiError, useApi } from "@/lib/api";
import { CatalogPlan, Interval, Summary, ahorroAnual, creditos, pesos } from "@/lib/billing";

export default function Planes() {
  const api = useApi();
  const router = useRouter();
  const [intervalo, setIntervalo] = useState<Interval>("year");
  const cat = useQuery({ queryKey: ["billing-plans"], queryFn: () => api<{ plans: CatalogPlan[] }>("/billing/plans") });
  const sum = useQuery({ queryKey: ["billing"], queryFn: () => api<Summary>("/billing/summary") });
  const elegir = useMutation({
    mutationFn: (plan: string) => api<{ url: string | null; changed: boolean }>("/billing/subscription/checkout", { method: "POST", body: JSON.stringify({ plan, interval: intervalo }) }),
    onSuccess: (r) => { if (r.url) window.location.href = r.url; else router.push("/saldo"); },
  });
  const actual = sum.data?.plan;
  const planes = cat.data?.plans ?? [];
  return (
    <Shell title="Planes" subtitle="Elige el que va con tu casa" back="/saldo" nav="inicio">
      <div role="radiogroup" aria-label="Cada cuándo pagas" className="mb-4 grid grid-cols-2 gap-2">
        {([["year", "Anual"], ["month", "Mensual"]] as const).map(([k, t]) => (
          <button key={k} role="radio" aria-checked={intervalo === k} onClick={() => setIntervalo(k)} className={`min-h-11 rounded-full text-[14px] font-extrabold ${intervalo === k ? "bg-[#183B56] text-white" : "g"}`}>{t}</button>
        ))}
      </div>
      <div className="flex flex-col gap-3">
        {planes.map((p) => {
          const es = actual?.code === p.code && (p.code === "free" || actual?.interval === intervalo);
          const precio = intervalo === "year" ? p.annual : p.monthly;
          return (
            <section key={p.code} className={`rounded-[28px] p-[18px] ${p.code === "plus" ? "gs" : "g"}`}>
              <div className="flex items-center gap-2"><h2 className="text-[22px] font-extrabold">{p.name}</h2>{es && <Chip tone="green" icon="check">Tu plan</Chip>}</div>
              <p className="mt-1 text-[28px] font-extrabold leading-none">{p.code === "free" ? "Gratis" : pesos(precio)}<span className="ml-1 text-[13px] font-bold text-muted">{p.code === "free" ? "" : intervalo === "year" ? "al año" : "al mes"}</span></p>
              {p.code !== "free" && intervalo === "year" && <p className="mt-1 text-[12.5px] font-bold text-[#235A3B]">Ahorras {pesos(ahorroAnual(p))} frente al pago mensual</p>}
              <ul className="mt-3 space-y-1 text-[14px] font-semibold">
                <li>Hasta {p.equipment} equipos en {p.properties} {p.properties === 1 ? "dirección" : "direcciones"}</li>
                <li>Hasta {p.max_per_request} cotizaciones por solicitud</li>
                {p.credits_per_year > 0 && <li>{creditos(p.credits_per_year)} incluidos al año</li>}
                <li>Créditos extra a {pesos(p.credit_price)} cada uno</li>
              </ul>
              {p.code !== "free" && !es && (
                <button onClick={() => elegir.mutate(p.code)} disabled={elegir.isPending} className="btn-primary mt-4 flex min-h-12 w-full items-center justify-center rounded-full text-[15px] font-extrabold">
                  {actual?.code === "free" ? `Empezar con ${p.name}` : `Cambiar a ${p.name}`}</button>
              )}
            </section>
          );
        })}
      </div>
      <ErrorNote text={(elegir.error as ApiError | null)?.message ?? null} />
      <p className="mx-1.5 mt-3 text-[12.5px] leading-snug text-muted">Precios en pesos con IVA incluido. Puedes cancelar cuando quieras y sigues con tu plan hasta que termine el periodo pagado.</p>
    </Shell>
  );
}
