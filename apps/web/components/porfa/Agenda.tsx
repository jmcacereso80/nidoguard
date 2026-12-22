"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Icon } from "@/components/Icon";
import { cap, cuando, diaCorto } from "@/lib/calendario";
import { Encargo, hora, primeraMayus, tipoDe } from "@/lib/porfa";

type Vista = "lista" | "semana" | "mes";
const VISTAS: { id: Vista; nombre: string }[] = [{ id: "lista", nombre: "Lista" }, { id: "semana", nombre: "Semana" }, { id: "mes", nombre: "Mes" }];
const INICIALES = ["L", "M", "M", "J", "V", "S", "D"];  // la semana empieza en lunes
const CLAVE = "porfa:agenda:vista";

const mismoDia = (a: Date, b: Date) => a.toDateString() === b.toDateString();
const mas = (d: Date, dias: number) => { const x = new Date(d); x.setDate(x.getDate() + dias); return x; };
const lunesDe = (d: Date) => mas(d, -((d.getDay() + 6) % 7));
const largo = (d: Date) => primeraMayus(d.toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" }));

function Fila({ e, conDia }: { e: Encargo; conDia?: boolean }) {
  return (
    <Link href={`/encargo/${e.id}`} className="mt-2 flex items-stretch gap-3.5">
      <span className="w-[62px] flex-none whitespace-nowrap text-[15px] font-bold leading-[1.35]">{hora(e.inicio!)}</span>
      <span aria-hidden="true" className="w-[3px] flex-none rounded-sm bg-[#12263F]" />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-[16px] font-bold leading-[1.35]">{e.resultado?.titulo ?? e.titulo}</span>
        {(conDia || e.resultado?.lugar) && <span className="mt-px block truncate text-[13px] text-[#4A5B73]">{conDia ? primeraMayus(new Date(e.inicio!).toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "short" })) : ""}{conDia && e.resultado?.lugar ? " · " : ""}{e.resultado?.lugar ? <span className="normal-case">{e.resultado.lugar}</span> : null}</span>}
      </span>
    </Link>
  );
}

/** Lo próximo que ya está agendado: una sola tarjeta, con el lugar como título y el día y la hora debajo. */
export function LoProximo({ agenda, proximo = false }: { agenda: Encargo[]; proximo?: boolean }) {
  const e = agenda.find((x) => x.inicio);
  const ahora = new Date();
  if (!e) return (
    <section aria-label="Lo próximo" className="rounded-[24px] bg-[#E6EEFF] p-4">
      <h2 className="text-[13px] font-bold text-[#3D4E66]">Lo próximo</h2>
      <p className="mt-1.5 text-[15px] leading-snug">Todavía no tienes nada agendado. Pídele algo a Porfa y aquí aparece lo que sigue.</p>
    </section>
  );
  return (
    <Link href={`/encargo/${e.id}`} aria-label={`Lo próximo: ${e.destino_nombre ?? e.titulo}`} className="block rounded-[24px] bg-[#E6EEFF] p-4">
      <span className="block text-[13px] font-bold text-[#3D4E66]">Lo próximo{proximo ? ` · ${cuando(e.inicio!, ahora).toLowerCase()}` : ""}</span>
      <span className="mt-2 flex items-center gap-3">
        <span aria-hidden="true" className="grid h-[46px] w-[46px] flex-none place-items-center rounded-full bg-white"><Icon name={tipoDe(e.tipo).icono} size={22} /></span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[21px] font-bold leading-[1.2]">{e.destino_nombre ?? e.resultado?.titulo ?? e.titulo}</span>
          <span className="mt-0.5 block text-[14px] text-[#3D4E66]">{tipoDe(e.tipo).nombre} · {diaCorto(e.inicio!, ahora).toLowerCase().replace(/^./, (c) => c.toUpperCase())}, {hora(e.inicio!)}</span>
        </span>
        <span className="flex text-[#3D4E66]"><Icon name="chevron" size={18} /></span>
      </span>
    </Link>
  );
}

/** La semana en una tira: puntos en los días con algo agendado. Día, Semana y Mes viven en /calendario. */
export function TiraSemana({ agenda }: { agenda: Encargo[] }) {
  const ahora = new Date();
  const lunes = lunesDe(ahora);
  const dias = Array.from({ length: 7 }, (_, i) => mas(lunes, i));
  const conCita = new Set(agenda.filter((e) => e.inicio).map((e) => new Date(e.inicio!).toDateString()));
  return (
    <section aria-label="Esta semana" className="rounded-[20px] border border-[#12263F]/8 bg-white px-3 pb-2 pt-1 shadow-[0_2px_10px_rgba(18,38,63,.04)]">
      <div className="flex items-center justify-between px-1">
        <h2 className="text-[14px] font-bold">Esta semana</h2>
        <Link href="/calendario" className="flex min-h-11 items-center gap-0.5 text-[14px] font-bold text-[#2B4BF2]">Ver calendario<Icon name="chevron" size={16} stroke={2.4} /></Link>
      </div>
      <Link href="/calendario" aria-label="Ver mi calendario" className="-mt-1 flex gap-0.5">
        {dias.map((d, i) => {
          const hoyEs = mismoDia(d, ahora);
          return (
            <span key={i} className={`flex flex-1 flex-col items-center gap-0.5 rounded-[14px] py-[7px] ${hoyEs ? "bg-[#12263F] text-[#F5F7FC]" : ""}`}>
              <span className={`text-[11px] font-semibold ${hoyEs ? "" : "text-[#4A5B73]"}`}>{INICIALES[i]}</span>
              <span className="text-[17px] font-bold leading-[1.1]">{d.getDate()}</span>
              <span aria-hidden="true" className="h-[5px] w-[5px] rounded-full" style={{ background: conCita.has(d.toDateString()) ? (hoyEs ? "#C9DCFF" : "#2B4BF2") : "transparent" }} />
            </span>
          );
        })}
      </Link>
    </section>
  );
}

/** Calendario de las citas agendadas: por día, por semana o por mes. */
export function Agenda({ agenda, conTitulo = true }: { agenda: Encargo[]; conTitulo?: boolean }) {
  const [vista, setVista] = useState<Vista>("lista");
  const [ancla, setAncla] = useState(() => new Date());
  useEffect(() => { try { const v = localStorage.getItem(CLAVE) as Vista | null; if (v && VISTAS.some((x) => x.id === v)) setVista(v); } catch {} }, []);
  const elegirVista = (v: Vista) => { setVista(v); try { localStorage.setItem(CLAVE, v); } catch {} };

  const ahora = new Date();
  const citas = agenda.filter((e) => e.inicio);
  const delDia = (d: Date) => citas.filter((e) => mismoDia(new Date(e.inicio!), d));
  const conCita = new Set(citas.map((e) => new Date(e.inicio!).toDateString()));
  const proxima = citas.find((e) => new Date(e.inicio!).getTime() >= new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate()).getTime());

  const lunes = lunesDe(ancla);
  const semana = Array.from({ length: 7 }, (_, i) => mas(lunes, i));
  const primero = new Date(ancla.getFullYear(), ancla.getMonth(), 1);
  const huecos = (primero.getDay() + 6) % 7;
  const diasMes = new Date(ancla.getFullYear(), ancla.getMonth() + 1, 0).getDate();
  const celdas: (Date | null)[] = [...Array(huecos).fill(null), ...Array.from({ length: diasMes }, (_, i) => new Date(ancla.getFullYear(), ancla.getMonth(), i + 1))];
  while (celdas.length % 7) celdas.push(null);

  const mover = (n: number) => setAncla((a) => vista === "mes" ? new Date(a.getFullYear(), a.getMonth() + n, 1) : mas(a, n * (vista === "semana" ? 7 : 1)));
  const titulo = vista === "semana" ? `${semana[0].toLocaleDateString("es-MX", { day: "numeric", month: "short" })} – ${semana[6].toLocaleDateString("es-MX", { day: "numeric", month: "short" })}`
    : cap(ancla.toLocaleDateString("es-MX", { month: "long", year: "numeric" }));

  const diaBoton = (d: Date) => {
    const sel = mismoDia(d, ancla), hoyEs = mismoDia(d, ahora);
    return (
      <button key={d.toISOString()} type="button" aria-label={largo(d)} aria-pressed={sel} onClick={() => setAncla(d)}
        className={`flex flex-1 flex-col items-center gap-0.5 rounded-[14px] py-[7px] ${sel ? "bg-[#12263F] text-[#F5F7FC]" : hoyEs ? "bg-[#E7EEF6]" : ""}`}>
        {vista === "semana" && <span className={`text-[11px] font-semibold ${sel ? "" : "text-[#4A5B73]"}`}>{INICIALES[(d.getDay() + 6) % 7]}</span>}
        <span className="text-[17px] font-bold leading-[1.1]">{d.getDate()}</span>
        <span aria-hidden="true" className="h-[5px] w-[5px] rounded-full" style={{ background: conCita.has(d.toDateString()) ? (sel ? "#C9DCFF" : "#2B4BF2") : "transparent" }} />
      </button>
    );
  };

  const lista = vista === "semana" ? semana.flatMap((d) => delDia(d)) : delDia(ancla);
  const vacio = vista === "semana" ? "No tienes nada esta semana." : "Nada agendado este día.";
  return (
    <section aria-label="Mi calendario" className="pt-1">
      {conTitulo && <h2 className="px-1 text-[20px] font-bold">Mi calendario</h2>}
      <div role="tablist" aria-label="Ver por" className="flex h-[38px] rounded-full bg-[#E7EEF6] p-0.5">
        {VISTAS.map((v) => (
          <button key={v.id} role="tab" aria-selected={vista === v.id} type="button" onClick={() => elegirVista(v.id)}
            className={`flex-1 rounded-full text-[14px] font-bold ${vista === v.id ? "bg-[#12263F] text-[#F5F7FC]" : "text-[#12263F]"}`}>{v.nombre}</button>
        ))}
      </div>
      {vista === "lista" ? <Lista citas={citas} ahora={ahora} /> : (<>
      <div className="mt-2.5 flex items-center gap-1">
        <button type="button" aria-label="Anterior" onClick={() => mover(-1)} className="grid h-9 w-9 place-items-center rounded-full bg-[#E7EEF6]"><span className="rotate-180"><Icon name="chevron" size={18} /></span></button>
        <p className="flex-1 text-center text-[15px] font-bold">{titulo}</p>
        <button type="button" aria-label="Siguiente" onClick={() => mover(1)} className="grid h-9 w-9 place-items-center rounded-full bg-[#E7EEF6]"><Icon name="chevron" size={18} /></button>
        {!mismoDia(ancla, ahora) && <button type="button" onClick={() => setAncla(new Date())} className="ml-1 h-9 rounded-full px-3 text-[13px] font-bold text-[#2B4BF2]">Hoy</button>}
      </div>

      {vista === "semana" && <div className="mt-2 flex gap-0.5">{semana.map(diaBoton)}</div>}
      {vista === "mes" && (
        <div className="mt-2">
          <div className="flex gap-0.5">{INICIALES.map((l, i) => <span key={i} className="flex-1 text-center text-[11px] font-semibold text-[#4A5B73]">{l}</span>)}</div>
          {Array.from({ length: celdas.length / 7 }, (_, r) => (
            <div key={r} className="mt-0.5 flex gap-0.5">{celdas.slice(r * 7, r * 7 + 7).map((d, i) => d ? diaBoton(d) : <span key={i} className="flex-1" />)}</div>
          ))}
        </div>
      )}

      <div className="mt-2">
        {vista === "mes" && <p className="text-[14px] font-bold text-[#4A5B73]">{largo(ancla)}</p>}
        {lista.length ? lista.map((e) => <Fila key={e.id} e={e} conDia={vista === "semana"} />) : (
          <div className="mt-3 rounded-[20px] border border-[#12263F]/8 bg-white p-4 text-center">
            <p className="text-[16px] font-bold">{vacio}</p>
            {proxima && (<>
              <p className="mt-1.5 text-[14px] leading-snug text-[#4A5B73]">Lo próximo es {diaCorto(proxima.inicio!, ahora).toLowerCase()}, {hora(proxima.inicio!)}{proxima.destino_nombre ? `, en ${proxima.destino_nombre}` : ""}.</p>
              <button type="button" onClick={() => setAncla(new Date(proxima.inicio!))} className="mt-3 flex h-12 w-full items-center justify-center rounded-full bg-[#2B4BF2] text-[16px] font-bold text-[#F5F7FC]">Ir a {diaCorto(proxima.inicio!, ahora).toLowerCase()}</button>
            </>)}
          </div>
        )}
      </div>
      </>)}
    </section>
  );
}

/** Vista "Lista": la tarjeta de lo próximo y todo lo agendado, agrupado por día. */
function Lista({ citas, ahora }: { citas: Encargo[]; ahora: Date }) {
  if (!citas.length) return (
    <div className="mt-4 rounded-[24px] bg-[#E6EEFF] p-4">
      <p className="text-[16px] font-bold">Todavía no tienes nada agendado.</p>
      <p className="mt-1.5 text-[14px] leading-snug text-[#3D4E66]">Pídele algo a Porfa y aquí aparece lo que sigue.</p>
      <Link href="/inicio" className="mt-3 flex h-12 w-full items-center justify-center rounded-full bg-[#2B4BF2] text-[16px] font-bold text-[#F5F7FC]">Pedirle algo a Porfa</Link>
    </div>
  );
  const dias: { d: Date; es: Encargo[] }[] = [];
  for (const e of citas) { const d = new Date(e.inicio!); const g = dias.find((x) => mismoDia(x.d, d)); if (g) g.es.push(e); else dias.push({ d, es: [e] }); }
  return (
    <div className="mt-4">
      <LoProximo agenda={citas} proximo />
      {dias.map(({ d, es }) => (
        <section key={d.toDateString()} aria-label={largo(d)} className="mt-5">
          <h3 className="px-1 font-sans text-[16px] font-bold capitalize text-[#3D4E66]">{d.toLocaleDateString("es-MX", { weekday: "long", day: "numeric" })}</h3>
          <div className="mt-1">{es.map((e) => <Fila key={e.id} e={e} />)}</div>
        </section>
      ))}
    </div>
  );
}
