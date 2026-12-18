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
import { LoProximo, TiraSemana } from "@/components/porfa/Agenda";
import { Gesto } from "@/components/porfa/ui";
import { Home, Me, useApi } from "@/lib/api";
import { Hoy, TIPOS } from "@/lib/porfa";

export default function Inicio() {
  const { isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  // Al volver con "atrás" (el teléfono guarda la pantalla tal cual), se quita el "cargando" y se puede pedir otra vez.
  useEffect(() => { const alVolver = () => setEnviando(false); window.addEventListener("pageshow", alVolver); return () => window.removeEventListener("pageshow", alVolver); }, []);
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
  const agenda = hoy.data?.agenda ?? [];
  const fecha = ahora.toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" });
  const nombre = (me.data?.user.first_name ?? "").trim();
  const inicial = (me.data?.user.first_name ?? me.data?.user.name ?? "").trim().charAt(0).toUpperCase();
  const enEso = hoy.data?.en_eso ?? [];
  const okPendiente = hoy.data?.necesita_ok ?? [];

  function pedir(e: React.FormEvent) {
    e.preventDefault();
    if (enviando) return;
    const q = texto.trim();
    setEnviando(true);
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
      <h1 className="mt-3.5 text-[34px] font-bold leading-[1.1] tracking-[-0.6px]">{nombre ? `Hola, ${nombre}` : "Hola"}</h1>
      <p className="mt-1 text-[15px] capitalize text-[#4A5B73]">{fecha}</p>
      <div className="mt-[18px] flex flex-col gap-3">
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
        <LoProximo agenda={agenda} />
        <TiraSemana agenda={agenda} />
      </div>
      <InstalarApp />

      <section aria-labelledby="acc" className="mt-auto rounded-[28px] border border-[#12263F]/8 bg-white px-3.5 pb-3.5 pt-4 shadow-[0_8px_24px_rgba(18,38,63,.10)]">
        <h2 id="acc" className="px-1 text-[22px] font-bold leading-[1.1]">Tú dile a Porfa.</h2>
        <div className="mt-3 flex gap-2 px-0.5">
          {TIPOS.map((t) => (
            <Link key={t.id} href={`/pedir/${t.id}`} aria-disabled={enviando} onClick={(e) => { if (enviando) e.preventDefault(); }}
              className={`flex h-11 flex-1 items-center justify-center rounded-full bg-[#E7EEF6] px-2 text-[14px] font-bold ${enviando ? "opacity-50" : ""}`}>{t.nombre}</Link>
          ))}
        </div>
        <form onSubmit={pedir} aria-busy={enviando} className="mt-3 flex items-center gap-1.5 rounded-full bg-[#F1F4F9] p-1">
          <label htmlFor="q" className="sr-only">Cuéntame qué necesitas</label>
          <input id="q" value={texto} onChange={(e) => setTexto(e.target.value)} readOnly={enviando} placeholder="Cuéntame qué necesitas"
            className={`h-11 min-w-0 flex-1 bg-transparent px-3 text-[16px] font-semibold placeholder:font-medium placeholder:text-[#4A5B73] focus:outline-none ${enviando ? "text-[#4A5B73]" : ""}`} />
          <button disabled={enviando} aria-label={enviando ? "Un momento, Porfa lo está leyendo" : "Pedirle a Porfa"} className="grid h-11 w-11 flex-none place-items-center rounded-full bg-[#2B4BF2] text-white">
            {enviando ? <span aria-hidden="true" className="h-5 w-5 animate-spin rounded-full border-[3px] border-white/40 border-t-white motion-reduce:animate-none" /> : <Icon name="chevron" size={22} stroke={2.6} />}
          </button>
        </form>
        <p role="status" aria-live="polite" className={`overflow-hidden px-3 text-[13px] font-semibold text-[#3D4E66] transition-all ${enviando ? "mt-2 max-h-6 opacity-100" : "max-h-0 opacity-0"}`}>{enviando ? "Un momento, Porfa lo está leyendo…" : ""}</p>
      </section>
    </main>
  );
}
