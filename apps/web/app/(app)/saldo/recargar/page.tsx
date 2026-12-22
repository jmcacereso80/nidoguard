"use client";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Shell, ErrorNote } from "@/components/Shell";
import { Note } from "@/components/servicios/ui";
import { ApiError, useApi } from "@/lib/api";
import { CREDIT_MAX, CREDIT_MIN, Summary, clampCantidad, creditos, pesos, total } from "@/lib/billing";

export default function Recargar() {
  const api = useApi();
  const q = useQuery({ queryKey: ["billing"], queryFn: () => api<Summary>("/billing/summary") });
  const [n, setN] = useState(5);
  const [metodo, setMetodo] = useState<"card" | "oxxo">("card");
  const pagar = useMutation({
    mutationFn: () => api<{ url: string }>("/billing/credits/checkout", { method: "POST", body: JSON.stringify({ quantity: n, method: metodo }) }),
    onSuccess: (r) => { window.location.href = r.url; },
  });
  const precio = q.data?.credit_price ?? 35;
  const grupos = q.data?.credit_bundles ?? null;
  return (
    <Shell title="Recargar créditos" subtitle="Un encargo por WhatsApp cuesta medio crédito; por llamada, 1 crédito" back="/saldo" nav="inicio">
      <section className="gs rounded-[30px] p-[18px]">
        <p className="text-[13px] font-bold text-muted">¿Cuántos créditos?</p>
        <div className="mt-2 flex items-center justify-between">
          <button aria-label="Menos" onClick={() => setN(clampCantidad(n - 1))} className="g grid h-12 w-12 place-items-center rounded-full text-[24px] font-extrabold">−</button>
          <p className="text-[48px] font-extrabold leading-none">{n}</p>
          <button aria-label="Más" onClick={() => setN(clampCantidad(n + 1))} className="g grid h-12 w-12 place-items-center rounded-full text-[24px] font-extrabold">+</button>
        </div>
        <input aria-label="Cantidad de créditos" type="range" min={CREDIT_MIN} max={CREDIT_MAX} value={n} onChange={(e) => setN(clampCantidad(Number(e.target.value)))} className="mt-3 w-full" />
        <p className="mt-1 text-center text-[12.5px] text-muted">De {CREDIT_MIN} a {CREDIT_MAX} · {grupos ? `3 por ${pesos(grupos["3"])}, 2 por ${pesos(grupos["2"])}, 1 por ${pesos(precio)}` : `${pesos(precio)} cada uno`}</p>
        <p className="mt-3 text-center text-[22px] font-extrabold">{pesos(total(n, precio, grupos))}</p>
      </section>

      <div role="radiogroup" aria-label="Forma de pago" className="mt-4 grid grid-cols-2 gap-2.5">
        {([["card", "Tarjeta"], ["oxxo", "Efectivo en OXXO"]] as const).map(([k, t]) => (
          <button key={k} role="radio" aria-checked={metodo === k} onClick={() => setMetodo(k)}
            className={`min-h-12 rounded-[20px] px-3 text-[14px] font-extrabold ${metodo === k ? "bg-[#2B4BF2] text-white" : "g"}`}>{t}</button>
        ))}
      </div>
      <button onClick={() => pagar.mutate()} disabled={pagar.isPending} className="btn mt-4 flex min-h-12 w-full items-center justify-center rounded-full text-[15px] font-extrabold">
        {pagar.isPending ? "Abriendo el pago…" : `Pagar ${pesos(total(n, precio, grupos))}`}</button>
      <ErrorNote text={(pagar.error as ApiError | null)?.message ?? null} />
      <Note>Compras {creditos(n)}. Duran 12 meses y si ningún técnico cotiza, los créditos vuelven a tu saldo.{metodo === "oxxo" ? " Te damos una ficha para pagar en OXXO." : ""}</Note>
    </Shell>
  );
}
