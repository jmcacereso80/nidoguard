import Link from "next/link";
import { Icon } from "@/components/Icon";
import { NO_COBRO, Tone } from "@/lib/servicios";

const TONE: Record<Tone, { bg: string; fg: string }> = {
  green: { bg: "rgba(43,75,242,.16)", fg: "#2B4BF2" }, cobre: { bg: "rgba(255,166,131,.24)", fg: "#12263F" },
  blue: { bg: "rgba(201,220,255,.28)", fg: "#2B4BF2" }, gray: { bg: "rgba(18,38,63,.10)", fg: "#4A5B73" },
};
export function Chip({ tone = "blue", icon, children }: { tone?: Tone; icon?: string; children: React.ReactNode }) {
  return <span className="chip" style={{ background: TONE[tone].bg, color: TONE[tone].fg }}>{icon && <Icon name={icon} size={13} stroke={2.4} />}{children}</span>;
}

/** Insignia de confianza: técnico con identidad verificada por Porfa. Verde #C9DCFF con texto azul de la marca (contraste 5.5:1; el blanco no pasa). */
export function VerificadoBadge() {
  return (
    <span className="inline-flex h-7 items-center gap-1.5 rounded-full pl-2 pr-3 text-[12.5px] font-extrabold" style={{ background: "#C9DCFF", color: "#2B4BF2" }}>
      <Icon name="shieldok" size={15} stroke={2.6} />Verificado por Porfa
    </span>
  );
}

/** Aviso fijo: aparece en cada pantalla donde hay un precio o una visita. */
export function NoCobro({ text = NO_COBRO }: { text?: string }) {
  return (
    <div className="flex items-start gap-2.5 rounded-[18px] px-3 py-2.5" style={{ background: "rgba(43,75,242,.13)" }}>
      <span className="mt-px text-[#2B4BF2]"><Icon name="wallet" size={18} stroke={2.2} /></span>
      <p className="text-[13px] font-semibold leading-snug text-[#12263F]">{text}</p>
    </div>
  );
}
export function Note({ icon = "info", children }: { icon?: string; children: React.ReactNode }) {
  return <p className="mx-1 mt-3 flex items-start gap-2 text-[12.5px] leading-snug text-muted"><span className="mt-px"><Icon name={icon} size={15} stroke={2.2} /></span><span>{children}</span></p>;
}
export function Label({ children }: { children: React.ReactNode }) { return <h2 className="mx-1.5 mb-2 mt-5 text-[14px] font-extrabold">{children}</h2>; }
export function Callout({ tone = "cobre", icon = "info", children }: { tone?: "cobre" | "red"; icon?: string; children: React.ReactNode }) {
  const c = tone === "red" ? { bg: "rgba(143,47,47,.10)", fg: "#8A2420" } : { bg: "rgba(255,166,131,.16)", fg: "#12263F" };
  return (
    <div className="flex items-start gap-2.5 rounded-[18px] px-3 py-2.5" style={{ background: c.bg }}>
      <span className="mt-px" style={{ color: tone === "red" ? "#C4302B" : "#12263F" }}><Icon name={icon} size={18} stroke={2.2} /></span>
      <div className="text-[13px] leading-snug" style={{ color: c.fg }}>{children}</div>
    </div>
  );
}
export function Summary({ icon = "wrench", title, sub }: { icon?: string; title: string; sub?: string | null }) {
  return (
    <div className="g mt-3 flex items-center gap-3 rounded-[24px] p-3.5">
      <span className="icon-tile"><Icon name={icon} size={20} /></span>
      <div className="min-w-0"><p className="text-[14.5px] font-extrabold leading-snug">{title}</p>{sub && <p className="text-[12.5px] text-muted">{sub}</p>}</div>
    </div>
  );
}
export function ConsentCheck({ checked, onChange, children }: { checked: boolean; onChange: (v: boolean) => void; children: React.ReactNode }) {
  return (
    <label className="mt-3 flex min-h-11 items-start gap-3 text-[13px] leading-snug">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 h-[22px] w-[22px] flex-none accent-[#2B4BF2]" />
      <span>{children}</span>
    </label>
  );
}
export function Steps({ items }: { items: [string, string][] }) {
  return (
    <div className="mt-3 flex flex-col gap-2.5">
      {items.map(([icon, text]) => (
        <div key={text} className="flex items-start gap-3">
          <span aria-hidden="true" className="grid h-[30px] w-[30px] flex-none place-items-center rounded-[10px] bg-[#DCE8FF] text-navy"><Icon name={icon} size={16} /></span>
          <span className="pt-1 text-[13px] leading-snug">{text}</span>
        </div>
      ))}
    </div>
  );
}
export function Timeline({ rows }: { rows: { state: "ok" | "now" | "wait"; text: string; sub?: string }[] }) {
  return (
    <div className="g mt-3 rounded-[26px] px-4 py-2">
      {rows.map((r) => (
        <div key={r.text} className="flex items-start gap-3 py-2.5">
          <span aria-hidden="true" className="grid h-7 w-7 flex-none place-items-center rounded-full"
            style={{ background: r.state === "ok" ? "#2B4BF2" : r.state === "now" ? "rgba(201,220,255,.35)" : "rgba(18,38,63,.10)", color: r.state === "ok" ? "#fff" : r.state === "now" ? "#2B4BF2" : "#4A5B73" }}>
            <Icon name={r.state === "ok" ? "check" : r.state === "now" ? "phone" : "clock"} size={15} stroke={2.6} /></span>
          <div><p className={`text-[14.5px] ${r.state === "wait" ? "font-semibold text-muted" : "font-extrabold"}`}>{r.text}</p>{r.sub && <p className="mt-px text-[12.5px] text-muted">{r.sub}</p>}</div>
        </div>
      ))}
    </div>
  );
}
export function KV({ icon, k, v }: { icon: string; k: string; v: string }) {
  return (
    <div className="flex items-center gap-3 py-2.5">
      <span className="text-navy"><Icon name={icon} size={20} /></span>
      <div className="min-w-0 flex-1"><p className="text-[12.5px] text-muted">{k}</p><p className="text-[14px] font-extrabold leading-snug">{v}</p></div>
    </div>
  );
}
export const Hr = () => <div className="h-px bg-navy/10" />;
export function Hero({ icon = "calendar", kicker, title, sub }: { icon?: string; kicker: string; title: string; sub: string }) {
  return (
    <div className="mt-4 flex flex-col items-center gap-1.5 text-center">
      <span aria-hidden="true" className="gd grid h-[68px] w-[68px] place-items-center rounded-full"><Icon name={icon} size={32} stroke={2.2} /></span>
      <p className="mt-1.5 text-[13px] font-bold text-muted">{kicker}</p>
      <p className="text-[24px] font-extrabold leading-tight">{title.charAt(0).toUpperCase() + title.slice(1)}</p>
      <p className="text-[15px] font-bold">{sub}</p>
    </div>
  );
}
export function Actions({ children }: { children: React.ReactNode }) { return <div className="mt-4 flex flex-col gap-2.5">{children}</div>; }
export function TextLink({ href, onClick, children, danger }: { href?: string; onClick?: () => void; children: React.ReactNode; danger?: boolean }) {
  const cls = `mx-auto flex min-h-11 items-center px-3 text-[14px] font-extrabold ${danger ? "text-[var(--ng-danger)]" : "text-navy"}`;
  return href ? <Link href={href} className={cls}>{children}</Link> : <button type="button" onClick={onClick} className={cls}>{children}</button>;
}
