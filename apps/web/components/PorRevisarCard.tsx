import Link from "next/link";
import { Icon } from "./Icon";

/** Resumen "Por revisar" con una dona: por revisar, leyendo y al dia. */
export function PorRevisarCard({ total, attention, reading }: { total: number; attention: number; reading: number }) {
  if (total === 0) return null;
  const ok = Math.max(total - attention - reading, 0);
  const R = 38, C = 2 * Math.PI * R;
  const parts = [
    { n: attention, color: "#183B56", label: "por revisar" },
    { n: reading, color: "#C18B58", label: "leyéndose" },
    { n: ok, color: "#D6E3EE", label: "al día" },
  ];
  let off = 0;
  const arcs = parts.filter((p) => p.n > 0).map((p) => {
    const len = (C * p.n) / total;
    const gap = parts.filter((x) => x.n > 0).length > 1 ? 2.2 : 0;
    const el = <circle key={p.label} cx="50" cy="50" r={R} fill="none" stroke={p.color} strokeWidth="12" strokeDasharray={`${Math.max(len - gap, 0.1)} ${C}`} strokeDashoffset={-off} />;
    off += len;
    return el;
  });
  const needs = attention + reading;
  const summary = `Por revisar: ${needs} de ${total} equipos. ` + parts.filter((p) => p.n > 0).map((p) => `${p.n} ${p.label}`).join(", ");
  return (
    <Link href={attention > 0 ? "/por-confirmar" : "/equipos"} aria-label={summary} className="g mt-3.5 flex items-center gap-3.5 rounded-[28px] py-3.5 pl-3.5 pr-4">
      <span className="relative h-[104px] w-[104px] flex-none">
        <svg aria-hidden="true" viewBox="0 0 100 100" width="104" height="104" className="block -rotate-90">
          <circle cx="50" cy="50" r={R} fill="none" stroke="rgba(24,59,86,.06)" strokeWidth="12" />
          {arcs}
        </svg>
        <span className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-[30px] font-extrabold leading-none tracking-[-1px] text-navy">{needs}</span>
          <span className="mt-px text-[11px] font-bold text-muted">de {total}</span>
        </span>
      </span>
      <span className="min-w-0 flex-1">
        <span className="flex items-center justify-between text-[17px] font-extrabold">Por revisar<Icon name="chevron" size={18} stroke={2.4} /></span>
        <span className="mt-2 flex flex-col gap-[5px] text-[13px] leading-tight text-ink">
          {parts.map((p) => (
            <span key={p.label} className="flex items-center gap-[9px]"><span aria-hidden="true" className="h-2.5 w-2.5 flex-none rounded-[5px]" style={{ background: p.color }} /><span><b className="font-extrabold">{p.n}</b> {p.label}</span></span>
          ))}
        </span>
      </span>
    </Link>
  );
}
