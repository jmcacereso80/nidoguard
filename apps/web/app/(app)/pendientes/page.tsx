"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@clerk/nextjs";
import { useQuery } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Logo } from "@/components/Logo";
import { Pulpo } from "@/components/porfa/Pulpo";
import { Tabs } from "@/components/porfa/Tabs";
import { FilaFecha, FilaPendiente } from "@/components/porfa/FilaPendiente";
import { useApi } from "@/lib/api";
import { Encargo } from "@/lib/porfa";
import { agrupar } from "@/lib/pendientes";

/** Todo lo que Porfa tiene en marcha, en cuatro grupos: tu OK, lo que ella hace, lo agendado y lo que ya quedó. */
export default function Pendientes() {
  const { isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const api = useApi();
  const [verListos, setVerListos] = useState(false);
  useEffect(() => { if (isLoaded && !isSignedIn) router.replace("/sign-in"); }, [isLoaded, isSignedIn, router]);
  const q = useQuery({ queryKey: ["encargos"], queryFn: () => api<Encargo[]>("/encargos", { quiet: true }), enabled: isLoaded && !!isSignedIn, retry: false,
    refetchInterval: (x) => (x.state.data?.some((e) => e.estado === "preguntando" || e.estado === "confirmando" || e.estado === "respuesta") ? 10000 : false) });
  const g = agrupar(q.data ?? []);
  const hay = g.ok.length + g.esto.length + g.agendado.length + g.listos.length > 0;

  const grupo = (titulo: string, n: number, hijos: React.ReactNode) => n > 0 && (
    <section aria-label={titulo} className="mt-5">
      <h2 className="mb-2 text-[18px] font-bold leading-[1.2]">{titulo} · {n}</h2>
      <div className="flex flex-col gap-2.5">{hijos}</div>
    </section>
  );

  return (
    <main className="mx-auto min-h-dvh w-full max-w-md bg-[#FBFCFE] px-5 pb-32 pt-6 text-[#12263F]">
      <div className="flex items-center"><Logo size={37} /></div>
      <h1 className="mt-4 text-[34px] font-bold leading-[1.1] tracking-[-0.6px]">Pendientes</h1>
      {q.isPending && <div aria-hidden="true" className="mt-5 flex animate-pulse flex-col gap-2.5"><div className="h-[84px] rounded-[20px] bg-[#E7EEF6]" /><div className="h-[84px] rounded-[20px] bg-[#E7EEF6]" /></div>}
      {!q.isPending && !hay && (
        <div className="mt-8 flex flex-col items-center text-center">
          <Pulpo pose="saluda" alto={150} alt="" />
          <p className="mt-3 text-[20px] font-bold font-display">Todo en orden</p>
          <p className="mt-1 max-w-[260px] text-[15px] text-[#4A5B73]">Cuando le pidas algo a Porfa, aquí lo ves.</p>
          <Link href="/inicio" className="mt-5 flex h-12 items-center justify-center rounded-full bg-[#2B4BF2] px-6 text-[16px] font-bold text-[#F5F7FC]">Pedirle algo a Porfa</Link>
        </div>
      )}
      {grupo("Necesita tu OK", g.ok.length, g.ok.map((e) => <FilaPendiente key={e.id} it={{ k: "ok", e }} compacta />))}
      {grupo("Porfa está en esto", g.esto.length, g.esto.map((e) => <FilaPendiente key={e.id} it={{ k: "esto", e }} />))}
      {grupo("Agendado", g.agendado.length, g.agendado.map((e) => <FilaFecha key={e.id} e={e} />))}
      {g.listos.length > 0 && (
        <section aria-label="Listo" className="mt-5">
          <button type="button" aria-expanded={verListos} onClick={() => setVerListos((v) => !v)} className="flex min-h-12 w-full items-center gap-2 px-1 text-left">
            <h2 className="flex-1 text-[18px] font-bold leading-[1.2]">Listos esta semana</h2>
            <span className="text-[16px] font-bold text-[#4A5B73]">{g.listos.length}</span>
            <span className={`flex text-[#4A5B73] transition-transform ${verListos ? "rotate-90" : ""}`}><Icon name="chevron" size={18} /></span>
          </button>
          {verListos && <div className="mt-1 flex flex-col gap-2.5">{g.listos.map((e) => (
            <Link key={e.id} href={`/encargo/${e.id}`} className="flex items-center gap-3 rounded-[20px] border border-[#12263F]/8 bg-white px-3.5 py-3">
              <span aria-hidden="true" className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E6EEFF]"><Icon name="check" size={20} stroke={2.6} /></span>
              <span className="min-w-0 flex-1 truncate font-display text-[16px] font-bold">{e.resultado?.titulo ?? e.titulo}</span>
            </Link>))}</div>}
          <Link href="/historial" className="mt-2 flex min-h-11 items-center px-1 text-[14px] font-bold text-[#2B4BF2]">Ver todo el historial</Link>
        </section>
      )}
      <Tabs />
    </main>
  );
}
