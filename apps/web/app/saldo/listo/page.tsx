"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Shell } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { useApi } from "@/lib/api";
import { Summary, creditos } from "@/lib/billing";

/** Stripe regresa aqui. El saldo llega con su aviso, asi que se revisa unos segundos hasta que aparezca. */
export default function Listo() {
  const api = useApi();
  const q = useQuery({ queryKey: ["billing", "listo"], queryFn: () => api<Summary>("/billing/summary"), refetchInterval: (x) => (x.state.dataUpdateCount < 8 && !x.state.data?.movements.length ? 2500 : false) });
  const s = q.data;
  const oxxo = s?.pending_oxxo[0];
  return (
    <Shell title={oxxo ? "Paga en OXXO" : "Recarga lista"} nav="inicio">
      <div className="g flex flex-col items-center gap-3 rounded-[30px] px-6 py-10 text-center">
        <span aria-hidden className="grid h-16 w-16 place-items-center rounded-full bg-[rgba(47,107,74,.18)] text-[#235A3B]"><Icon name="check" size={30} stroke={2.8} /></span>
        {oxxo ? (<>
          <p className="text-[17px] font-extrabold">Tu ficha está lista</p>
          <p className="text-sm text-muted">Págala en cualquier OXXO. Cuando llegue el pago, tus {creditos(oxxo.quantity)} aparecen en tu saldo. También te la mandamos por correo.</p>
          <a href={oxxo.voucher_url} className="btn-primary flex min-h-12 items-center rounded-full px-6 text-[15px] font-extrabold">Ver mi ficha</a>
        </>) : (<>
          <p className="text-[17px] font-extrabold">{s ? `Ya tienes ${creditos(s.balance.total)}` : "Confirmando tu pago…"}</p>
          <p className="text-sm text-muted">Si todavía no ves tu saldo, en un momento se actualiza.</p>
        </>)}
        <Link href="/saldo" className="min-h-11 pt-2 text-[14px] font-extrabold text-navy">Ver mi saldo</Link>
      </div>
    </Shell>
  );
}
