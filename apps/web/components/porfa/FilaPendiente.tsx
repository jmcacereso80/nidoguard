import Link from "next/link";
import { Icon } from "@/components/Icon";
import { Pulpo } from "@/components/porfa/Pulpo";
import { Encargo, hora, tipoDe } from "@/lib/porfa";
import { diaCorto } from "@/lib/calendario";
import { Item, diaSemanaCorto, pideDato, poseEsto, textoEsto } from "@/lib/pendientes";

const flecha = <span className="flex flex-none text-[#4A5B73]"><Icon name="chevron" size={18} /></span>;

/** Una fila de pendiente, tal como en el lienzo: "Necesita tu OK" (durazno), "Porfa está en esto" (con el pulpito) o agendado (con el cuadrito de fecha). */
export function FilaPendiente({ it, compacta = false }: { it: Item; compacta?: boolean }) {
  const { e } = it;
  if (it.k === "ok") {
    const v = e.vueltas.at(-1);
    const dato = pideDato(e);
    const sub = dato ? (e.dato_pendiente ?? "Necesito un dato tuyo") : v?.horarios.length ? (compacta ? `Escoge uno de ${v.horarios.length} horarios` : `${e.destino_nombre ?? "El lugar"} tiene ${v.horarios.length} horarios`) : (v?.resumen ?? "Ya me contestaron");
    if (compacta) return (
      <Link href={`/encargo/${e.id}`} className="flex items-center gap-3 rounded-[20px] bg-[#FFD3C2] px-3.5 py-3">
        <span aria-hidden="true" className="grid h-12 w-12 flex-none place-items-center rounded-full bg-[#FDFDFF]"><Icon name={tipoDe(e.tipo).icono} size={22} /></span>
        <span className="min-w-0 flex-1"><span className="block truncate font-display text-[18px] font-bold leading-[1.2]">{e.titulo}</span><span className="mt-0.5 block text-[14px] leading-[1.3]">{sub}</span></span>
        {flecha}
      </Link>
    );
    return (
      <section aria-label={dato ? "Porfa necesita un dato tuyo" : "Necesita tu OK"} className="rounded-[24px] bg-[#FFD3C2] px-4 pb-4 pt-3.5">
        <h3 className="text-[13px] font-bold">{dato ? "Porfa necesita un dato tuyo" : "Necesita tu OK"}</h3>
        <div className="mt-2 flex items-center gap-3">
          <span aria-hidden="true" className="grid h-[46px] w-[46px] flex-none place-items-center rounded-full bg-[#FDFDFF]"><Icon name={tipoDe(e.tipo).icono} size={22} /></span>
          <div className="min-w-0 flex-1"><p className="truncate font-display text-[20px] font-bold leading-[1.15]">{e.titulo}</p><p className="mt-0.5 text-[14px] leading-[1.3]">{sub}</p></div>
        </div>
        <Link href={`/encargo/${e.id}`} className="mt-3 flex h-12 w-full items-center justify-center rounded-full bg-[#2B4BF2] text-[16px] font-bold text-[#F5F7FC]">{dato ? "Responder" : "Escoger horario"}</Link>
      </section>
    );
  }
  if (it.k === "esto") return (
    <Link href={`/encargo/${e.id}`} className="flex items-center gap-3 rounded-[20px] border border-[#12263F]/8 bg-white px-3.5 py-3 shadow-[0_2px_10px_rgba(18,38,63,.04)]">
      <span aria-hidden="true" className="grid h-12 w-12 flex-none place-items-center overflow-hidden rounded-full bg-[#E6EEFF]"><Pulpo pose={poseEsto(e)} alto={40} /></span>
      <span className="min-w-0 flex-1"><span className="block text-[13px] font-semibold text-[#3D4E66]">Porfa está en esto</span><span className="block truncate font-display text-[18px] font-bold leading-[1.2]">{e.titulo}</span><span className="block text-[14px] text-[#4A5B73]">{textoEsto(e)}</span></span>
      {flecha}
    </Link>
  );
  return <FilaFecha e={e} />;
}

export function FilaFecha({ e }: { e: Encargo }) {
  const d = new Date(e.inicio!);
  return (
    <Link href={`/encargo/${e.id}`} className="flex items-center gap-3 rounded-[20px] border border-[#12263F]/8 bg-white px-3.5 py-3 shadow-[0_2px_10px_rgba(18,38,63,.04)]">
      <span aria-hidden="true" className="flex h-[52px] w-12 flex-none flex-col items-center justify-center rounded-[14px] bg-[#E6EEFF]"><span className="text-[11px] font-bold leading-none text-[#3D4E66]">{diaSemanaCorto(e.inicio!)}</span><span className="mt-0.5 text-[22px] font-bold leading-none">{d.getDate()}</span></span>
      <span className="min-w-0 flex-1"><span className="block truncate font-display text-[18px] font-bold leading-[1.2]">{e.destino_nombre ?? e.resultado?.titulo ?? e.titulo}</span><span className="block text-[14px] text-[#4A5B73]">{tipoDe(e.tipo).nombre} · {diaCorto(e.inicio!, new Date()).toLowerCase()}, {hora(e.inicio!)}</span></span>
      {flecha}
    </Link>
  );
}
