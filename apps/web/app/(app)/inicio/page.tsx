"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@clerk/nextjs";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Logo } from "@/components/Logo";
import { Tutorial } from "@/components/Tutorial";
import { InstalarApp } from "@/components/InstalarApp";
import { Gesto } from "@/components/porfa/ui";
import { Home, Me, useApi } from "@/lib/api";
import { Hoy, TIPOS, hora } from "@/lib/porfa";

const DIAS = ["D", "L", "M", "M", "J", "V", "S"];

export default function Inicio() {
  const { isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const [texto, setTexto] = useState("");
  useEffect(() => { if (isLoaded && !isSignedIn) router.replace("/sign-in"); }, [isLoaded, isSignedIn, router]);

  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me"), enabled: isLoaded && !!isSignedIn, retry: false });
  // Porfa no pide "crear tu hogar": la primera vez se crea sola y la persona ya puede pedir.
  useEffect(() => {
    if (me.data && !me.data.home) api<Home>("/home", { method: "POST", body: JSON.stringify({ name: "Mi casa" }) }).then(() => qc.invalidateQueries({ queryKey: ["me"] })).catch(() => {});
  }, [me.data, api, qc]);
  // "Tu día" se pide al mismo tiempo que "me" (antes esperaba a que llegara), sin barra de "Cargando…" y solo se refresca solo si Porfa está en algo.
  const hoy = useQuery({ queryKey: ["hoy"], queryFn: () => api<Hoy>("/hoy", { quiet: true }), enabled: isLoaded && !!isSignedIn, retry: false,
    refetchInterval: (q) => (q.state.data?.en_eso?.length || q.state.data?.necesita_ok?.length ? 10000 : false) });
  useEffect(() => { if (me.data?.home && hoy.isError) hoy.refetch(); }, [me.data?.home]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Lo que se va a usar al tocar "Cita", "Servicio"…, ya listo antes de tocar.
  useEffect(() => {
    if (!isLoaded || !isSignedIn) return;
    qc.prefetchQuery({ queryKey: ["contactos"], queryFn: () => api("/contactos", { quiet: true }) });
    qc.prefetchQuery({ queryKey: ["familia"], queryFn: () => api("/familia", { quiet: true }) });
    qc.prefetchQuery({ queryKey: ["prefs"], queryFn: () => api("/preferencias", { quiet: true }) });
  }, [isLoaded, isSignedIn, api, qc]);

  const ahora = new Date();
  const lunes = new Date(ahora); lunes.setDate(ahora.getDate() - ((ahora.getDay() + 6) % 7));
  const semana = Array.from({ length: 7 }, (_, i) => { const d = new Date(lunes); d.setDate(lunes.getDate() + i); return d; });
  const conCita = new Set((hoy.data?.agenda ?? []).filter((e) => e.inicio).map((e) => new Date(e.inicio!).toDateString()));
  const nombreDia = ahora.toLocaleDateString("es-MX", { weekday: "long" });
  const inicial = (me.data?.user.first_name ?? me.data?.user.name ?? "").trim().charAt(0).toUpperCase();
  const proximas = (hoy.data?.agenda ?? []).filter((e) => e.inicio && new Date(e.inicio).toDateString() === ahora.toDateString());
  const enEso = hoy.data?.en_eso ?? [];
  const okPendiente = hoy.data?.necesita_ok ?? [];
  const vacio = hoy.isSuccess && !okPendiente.length && !enEso.length && !(hoy.data?.agenda.length);

  function pedir(e: React.FormEvent) {
    e.preventDefault();
    const q = texto.trim();
    router.push(q ? `/pedir/cita?que=${encodeURIComponent(q)}&libre=1` : "/pedir/cita");
  }

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col bg-[#FBFCFE] px-5 pb-6 pt-6 text-[#12263F]">
      <Tutorial />
      <div className="flex h-11 items-center gap-2">
        <Logo size={32} />
        <span className="flex-1" />
        <Link href="/cuenta" aria-label="Mi cuenta y mi familia" className="grid h-11 w-11 place-items-center rounded-full bg-[#E7EEF6] text-[16px] font-bold">{inicial || <Icon name="user" size={22} />}</Link>
      </div>
      <h1 className="mt-3.5 text-[40px] font-bold capitalize leading-[1.1] tracking-[-0.8px]">{nombreDia}</h1>
      <div aria-label="Esta semana" className="mt-2.5 flex gap-0.5">
        {semana.map((d) => {
          const hoyEs = d.toDateString() === ahora.toDateString();
          return (
            <span key={d.toISOString()} className={`flex flex-1 flex-col items-center gap-0.5 rounded-[14px] py-[7px] ${hoyEs ? "bg-[#12263F] text-[#F5F7FC]" : ""}`}>
              <span className={`text-[11px] font-semibold ${hoyEs ? "" : "text-[#4A5B73]"}`}>{DIAS[d.getDay()]}</span>
              <span className="text-[19px] font-bold leading-[1.1]">{d.getDate()}</span>
              <span aria-hidden="true" className="h-[5px] w-[5px] rounded-full" style={{ background: conCita.has(d.toDateString()) ? "#2B4BF2" : hoyEs ? "#C9DCFF" : "transparent" }} />
            </span>
          );
        })}
      </div>

      <div className="mt-3.5 flex flex-col gap-3">
        {hoy.isPending && (<div aria-hidden="true" className="flex animate-pulse flex-col gap-3"><div className="h-24 rounded-[26px] bg-[#E7EEF6]" /><div className="h-16 rounded-[26px] bg-[#E7EEF6]" /></div>)}
        {okPendiente.map((e) => (
          <section key={e.id} aria-label="Necesita tu OK" className="rounded-[26px] bg-[#FFD3C2] p-4">
            <h2 className="text-[14px] font-bold leading-[1.3]">Necesita tu OK</h2>
            <div className="mt-2.5 flex items-center gap-3">
              <span aria-hidden="true" className="grid h-12 w-12 flex-none place-items-center rounded-full bg-[#FDFDFF]"><Icon name={TIPOS.find((t) => t.id === e.tipo)?.icono ?? "calendar"} size={24} /></span>
              <div className="min-w-0 flex-1">
                <h3 className="text-[23px] font-bold leading-[1.1]">{e.titulo}</h3>
                <p className="mt-[3px] text-[14px] leading-[1.35]">{e.vueltas.at(-1)?.horarios.length ? `${e.destino_nombre ?? "El lugar"} tiene ${e.vueltas.at(-1)!.horarios.length} horarios` : (e.vueltas.at(-1)?.resumen ?? "Ya me contestaron")}</p>
              </div>
            </div>
            <Link href={`/encargo/${e.id}`} className="mt-3.5 flex h-12 w-full items-center justify-center rounded-full bg-[#2B4BF2] text-[16px] font-bold text-[#F5F7FC]">Ver respuesta</Link>
          </section>
        ))}
        {enEso.map((e) => (
          <Link key={e.id} href={`/encargo/${e.id}`} className="block rounded-[20px] bg-[#E6EEFF] px-4 py-3">
            <span className="flex items-center gap-3">
              <Gesto nombre="en-llamada" tam={36} />
              <span className="min-w-0 flex-1"><span className="block text-[13px] text-[#3D4E66]">Porfa está en esto</span><span className="block truncate text-[16px] font-bold leading-[1.3]">{e.titulo}</span></span>
              <span className="flex text-[#4A5B73]"><Icon name="chevron" size={18} /></span>
            </span>
          </Link>
        ))}
        <section aria-label="Tu día" className="px-1 pt-1">
          <h2 className="text-[20px] font-bold">Tu día</h2>
          {proximas.length ? proximas.map((e) => (
            <Link key={e.id} href={`/encargo/${e.id}`} className="mt-2 flex items-stretch gap-3.5">
              <span className="w-[62px] whitespace-nowrap text-[15px] font-bold leading-[1.35]">{hora(e.inicio!)}</span>
              <span aria-hidden="true" className="w-[3px] flex-none rounded-sm bg-[#12263F]" />
              <span className="flex-1"><span className="block text-[16px] font-bold leading-[1.35]">{e.resultado?.titulo ?? e.titulo}</span>{e.resultado?.lugar && <span className="mt-px block text-[13px] text-[#4A5B73]">{e.resultado.lugar}</span>}</span>
            </Link>
          )) : <p className="mt-2 text-[15px] text-[#4A5B73]">{vacio ? "Aquí vas a ver tus citas. Pídele algo a Porfa y ella se encarga." : "Nada agendado para hoy."}</p>}
        </section>
      </div>
      <InstalarApp />

      <div className="mt-auto pt-6">
        <div className="flex justify-between">
          {TIPOS.map((t) => (
            <Link key={t.id} href={`/pedir/${t.id}`} className="flex w-16 flex-col items-center gap-[5px] text-[12px] font-bold">
              <span aria-hidden="true" className="grid h-[46px] w-[46px] place-items-center rounded-full bg-[#E7EEF6]"><Icon name={t.icono} size={22} /></span>{t.nombre}
            </Link>
          ))}
        </div>
        <form onSubmit={pedir} className="mt-3.5 flex items-center gap-2">
          <label htmlFor="q" className="sr-only">Cuéntame qué necesitas</label>
          <input id="q" value={texto} onChange={(e) => setTexto(e.target.value)} placeholder="Cuéntame qué necesitas"
            className="h-[52px] min-w-0 flex-1 rounded-full border border-[#12263F]/12 bg-white px-5 text-[16px] font-semibold placeholder:font-medium placeholder:text-[#4A5B73] focus:outline-none focus:ring-2 focus:ring-[#12263F]" />
          <button aria-label="Pedirle a Porfa" className="grid h-[52px] w-[52px] flex-none place-items-center rounded-full bg-[#2B4BF2] text-white"><Icon name="chevron" size={22} stroke={2.6} /></button>
        </form>
      </div>
    </main>
  );
}
