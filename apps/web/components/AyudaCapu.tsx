import Link from "next/link";
import { Icon } from "./Icon";

/** Capu pregunta si necesitas ayuda y abre la solicitud de servicio. */
export function AyudaCapu() {
  return (
    <Link href="/servicios/nuevo" aria-label="¿Ayuda con un equipo? Pedir ayuda" className="relative mt-3 block h-[150px]">
      <span aria-hidden="true" className="absolute bottom-0.5 left-2 h-4 w-28 rounded-[50%]" style={{ background: "radial-gradient(ellipse,rgba(16,43,64,.28),rgba(16,43,64,0) 70%)" }} />
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/capu.png" alt="Capu, tu perrito guardián" width={94} height={134} className="absolute bottom-2 left-3.5 block" style={{ filter: "drop-shadow(0 10px 14px rgba(16,43,64,.18))" }} />
      <span className="g absolute bottom-4 left-[118px] right-0 top-1.5 flex flex-col justify-between rounded-[30px_30px_30px_10px] py-3.5 pl-5 pr-4"
            style={{ background: "linear-gradient(160deg,rgba(255,255,255,.9),rgba(250,232,212,.8))" }}>
        <span className="text-[23px] font-extrabold leading-[1.08] tracking-[-0.6px] text-ink">¿Ayuda con un equipo?</span>
        <span className="flex items-center justify-between gap-2">
          <span className="text-[12.5px] font-semibold leading-snug text-muted">Yo te consigo técnico.</span>
          <span className="inline-flex h-9 flex-none items-center gap-1 rounded-full bg-navy pl-3.5 pr-2.5 text-[13px] font-extrabold text-white shadow-[0_8px_18px_rgba(24,59,86,.3)]">Pedir<Icon name="chevron" size={14} stroke={2.6} /></span>
        </span>
      </span>
    </Link>
  );
}
