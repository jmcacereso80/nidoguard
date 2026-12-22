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
import { Pulpo } from "@/components/porfa/Pulpo";
import { Tabs } from "@/components/porfa/Tabs";
import { FilaPendiente } from "@/components/porfa/FilaPendiente";
import { Home, Me, useApi } from "@/lib/api";
import { Clasificacion, Hoy, adivinarTipo } from "@/lib/porfa";
import { elegirInicio, pideDato } from "@/lib/pendientes";

const EJEMPLOS = ["Cita con el veterinario", "Cotizar un plomero", "Reservar una mesa", "Reclamar un cobro"];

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
  // "Tu día" se pide al mismo tiempo que "me", sin barra de "Cargando…" y solo se refresca solo si Porfa está en algo.
  const hoy = useQuery({ queryKey: ["hoy"], queryFn: () => api<Hoy>("/hoy", { quiet: true }), enabled: isLoaded && !!isSignedIn, retry: false,
    refetchInterval: (q) => (q.state.data?.en_eso?.length || q.state.data?.necesita_ok?.length ? 10000 : false) });
  useEffect(() => { if (me.data?.home && hoy.isError) hoy.refetch(); }, [me.data?.home]);   // eslint-disable-line react-hooks/exhaustive-deps
  // Lo que se va a usar al pedir, ya listo antes de tocar.
  useEffect(() => {
    if (!isLoaded || !isSignedIn) return;
    qc.prefetchQuery({ queryKey: ["contactos"], queryFn: () => api("/contactos", { quiet: true }) });
    qc.prefetchQuery({ queryKey: ["familia"], queryFn: () => api("/familia", { quiet: true }) });
    qc.prefetchQuery({ queryKey: ["prefs"], queryFn: () => api("/preferencias", { quiet: true }) });
  }, [isLoaded, isSignedIn, api, qc]);

  const fechaLarga = new Date().toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" });
  const fecha = fechaLarga.charAt(0).toUpperCase() + fechaLarga.slice(1);   // "Lunes, 21 de diciembre" (con "capitalize" salía "De")
  const nombre = (me.data?.user.first_name ?? "").trim();
  const inicial = (me.data?.user.first_name ?? me.data?.user.name ?? "").trim().charAt(0).toUpperCase();
  const enEso = hoy.data?.en_eso ?? [];
  const items = elegirInicio([...(hoy.data?.necesita_ok ?? []), ...enEso.filter(pideDato)], enEso.filter((e) => !pideDato(e)), hoy.data?.agenda ?? []);
  const sinNada = !hoy.isPending && items.length === 0;

  async function pedir(e: React.FormEvent) {
    e.preventDefault();
    if (enviando) return;
    const q = texto.trim();
    setEnviando(true);
    if (!q) return router.push("/pedir/cita");
    // Un modelo rapido adivina el tipo y el lugar (cenar = plan > Restaurantes); si tarda o falla, palabras clave. En el paso siguiente la persona puede corregirlo.
    let c: Clasificacion = { tipo: null, subtipo: null };
    try { c = await api<Clasificacion>("/encargos/clasificar", { method: "POST", quiet: true, body: JSON.stringify({ que: q }) }); } catch { /* sigue con palabras clave */ }
    router.push(`/pedir/${c.tipo ?? adivinarTipo(q)}?que=${encodeURIComponent(q)}${c.subtipo ? `&subtipo=${encodeURIComponent(c.subtipo)}` : ""}&libre=1`);
  }

  const caja = (
    <div className="rounded-[28px] border border-[#12263F]/8 bg-white px-3.5 pb-3 pt-2.5 shadow-[0_8px_24px_rgba(18,38,63,.10)]">
      <form onSubmit={pedir} aria-busy={enviando} className="flex items-center gap-1.5 rounded-full bg-[#F1F4F9] p-1 pl-2">
        <label htmlFor="q" className="sr-only">¿Qué necesitas?</label>
        <input id="q" value={texto} onChange={(e) => setTexto(e.target.value)} readOnly={enviando} placeholder="¿Qué necesitas?" autoComplete="off" enterKeyHint="send"
          className={`h-12 min-w-0 flex-1 bg-transparent px-2.5 text-[17px] font-semibold placeholder:font-medium placeholder:text-[#4A5B73] focus:outline-none ${enviando ? "text-[#4A5B73]" : ""}`} />
        <button disabled={enviando} aria-label={enviando ? "Un momento, Porfa lo está leyendo" : "Pedirle a Porfa"} className="grid h-12 w-12 flex-none place-items-center rounded-full bg-[#2B4BF2] text-white active:scale-95">
          {enviando ? <span aria-hidden="true" className="h-[22px] w-[22px] animate-spin rounded-full border-[3px] border-white/40 border-t-white motion-reduce:animate-none" /> : <Icon name="chevron" size={24} stroke={2.6} />}
        </button>
      </form>
      {enviando ? (
        <p role="status" aria-live="polite" className="px-2 pb-1 pt-3 text-[14px] font-bold text-[#3D4E66]">Un momento, Porfa lo está leyendo…</p>
      ) : !sinNada && (
        <div className="sin-barra -mr-3.5 mt-3 flex gap-2 overflow-x-auto pb-1 pr-3.5" role="group" aria-label="Ideas">
          {EJEMPLOS.map((t) => (
            <button key={t} type="button" onClick={() => { setTexto(t); document.getElementById("q")?.focus(); }} className="h-10 flex-none whitespace-nowrap rounded-full bg-[#E7EEF6] px-3.5 text-[14px] font-bold">{t}</button>
          ))}
        </div>
      )}
    </div>
  );

  const avatar = (
    <Link href="/cuenta" aria-label="Mi cuenta y mi familia" className="grid h-11 w-11 place-items-center rounded-full bg-[#E7EEF6] text-[16px] font-bold">{inicial || <Icon name="user" size={22} />}</Link>
  );

  return (
    <main className="mx-auto min-h-dvh w-full max-w-md bg-[#FBFCFE] px-5 pb-32 pt-6 text-[#12263F]">
      <Tutorial />
      {sinNada && !enviando ? (
        <div className="flex flex-col items-center text-center">
          <div className="flex w-full items-center"><Logo size={37} /><span className="flex-1" />{avatar}</div>
          <p className="mt-5 text-[15px] font-semibold text-[#4A5B73]">{nombre ? `Hola, ${nombre}` : "Hola"}</p>
          <Pulpo pose="saluda" alto={196} alt="Porfa te saluda" className="mt-1" />
          <h1 className="mt-3 text-[30px] font-bold leading-[1.1] tracking-[-0.5px]">Tú dile a Porfa.</h1>
          <p className="mx-auto mt-1.5 max-w-[280px] text-[16px] leading-snug text-[#4A5B73]">Cuéntame qué necesitas y yo hago los pendientes.</p>
          <div className="mt-5 w-full text-left">{caja}</div>
          <p className="mt-6 w-full text-left text-[14px] font-bold text-[#4A5B73]">Por ejemplo</p>
          <ul className="mt-2 flex w-full flex-col gap-2">
            {[EJEMPLOS[0], EJEMPLOS[1], EJEMPLOS[3]].map((t) => (
              <li key={t}><button type="button" onClick={() => { setTexto(t); document.getElementById("q")?.focus(); }} className="flex h-[52px] w-full items-center justify-between rounded-[18px] border border-[#12263F]/8 bg-white px-4 text-left text-[16px] font-bold shadow-[0_2px_10px_rgba(18,38,63,.04)]">{t}<span className="flex text-[#4A5B73]"><Icon name="chevron" size={18} /></span></button></li>
            ))}
          </ul>
        </div>
      ) : (
        <>
          <div className="flex items-center"><Logo size={37} /><span className="flex-1" />{avatar}</div>
          <div className="mt-3.5 flex items-end justify-between gap-2">
            <div className="min-w-0 pb-2">
              <h1 className="text-[34px] font-bold leading-[1.1] tracking-[-0.6px]">{nombre ? `Hola, ${nombre}` : "Hola"}</h1>
              <p className="mt-1 text-[15px] text-[#4A5B73]">{fecha}</p>
            </div>
            <Pulpo pose={enviando ? "busca" : "saluda"} alto={104} alt={enviando ? "Porfa está leyendo" : "Porfa te saluda"} />
          </div>
          <div className="mt-3">{caja}</div>
          <section aria-label="Tus pendientes" className={`mt-6 transition-opacity ${enviando ? "pointer-events-none opacity-40" : ""}`} aria-hidden={enviando}>
            <div className="flex items-center justify-between">
              <h2 className="text-[20px] font-bold leading-[1.2]">Tus pendientes</h2>
              <Link href="/pendientes" className="flex min-h-11 items-center text-[14px] font-bold text-[#2B4BF2]">Ver todos</Link>
            </div>
            <div className="flex flex-col gap-2.5">
              {hoy.isPending && (<div aria-hidden="true" className="flex animate-pulse flex-col gap-2.5"><div className="h-[84px] rounded-[20px] bg-[#E7EEF6]" /><div className="h-[84px] rounded-[20px] bg-[#E7EEF6]" /></div>)}
              {items.map((it) => <FilaPendiente key={`${it.k}${it.e.id}`} it={it} />)}
            </div>
          </section>
          <div className="mt-4"><InstalarApp /></div>
        </>
      )}
      <Tabs />
    </main>
  );
}
