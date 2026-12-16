import Link from "next/link";
import { Icon } from "./Icon";

/** Tarjeta de inicio: invita a pedirle a Porfa que consiga un tecnico. */
export function AyudaPorfa() {
  return (
    <Link href="/servicios/nuevo" aria-label="¿Ayuda con un equipo? Pedir ayuda" className="g mt-3 flex items-center gap-4 p-4">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/marca/porfa-gesto-escucha.svg" alt="" width={56} height={56} className="block flex-none" />
      <span className="flex min-w-0 flex-1 flex-col gap-1">
        <span className="font-[family-name:var(--porfa-letra-titulo)] text-[22px] font-bold leading-[1.1] text-ink">¿Ayuda con un equipo?</span>
        <span className="text-[13px] font-semibold leading-snug text-muted">Tú dile a Porfa.</span>
      </span>
      <span className="inline-flex h-10 flex-none items-center gap-1 rounded-full bg-navy pl-4 pr-3 text-[14px] font-bold text-white">Pedir<Icon name="chevron" size={14} stroke={2.6} /></span>
    </Link>
  );
}
