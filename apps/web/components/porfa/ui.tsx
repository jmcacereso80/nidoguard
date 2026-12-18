"use client";
import Link from "next/link";
import { Icon } from "@/components/Icon";

export const AZUL = "#2B4BF2", TINTA = "#12263F", DURAZNO = "#FFA683", CIELO = "#C9DCFF", GRIS = "#4A5B73";

/** Marco de toda pantalla de Porfa: fondo claro, encabezado con volver y titulo en Gabarito. */
export function Pantalla({ titulo, atras, derecha, children, pie }: { titulo?: string; atras?: string | (() => void); derecha?: React.ReactNode; children: React.ReactNode; pie?: React.ReactNode }) {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col bg-[#FBFCFE] px-5 pb-8 pt-6 text-[#12263F]">
      {(titulo || atras) && (
        <header className="mb-4 flex min-h-11 items-center gap-3">
          {atras && (typeof atras === "string"
            ? <Link href={atras} aria-label="Volver" className="grid h-11 w-11 flex-none place-items-center rounded-full border border-[#12263F]/10 bg-white"><Icon name="back" size={22} /></Link>
            : <button type="button" onClick={atras} aria-label="Volver" className="grid h-11 w-11 flex-none place-items-center rounded-full border border-[#12263F]/10 bg-white"><Icon name="back" size={22} /></button>)}
          {titulo && <h1 className="flex-1 text-[30px] font-bold leading-[1.1] tracking-[-0.5px]">{titulo}</h1>}
          {derecha}
        </header>
      )}
      <div className="flex flex-1 flex-col">{children}</div>
      {pie}
    </main>
  );
}

export const boton = "flex h-14 w-full items-center justify-center gap-2 rounded-full bg-[#2B4BF2] text-[17px] font-bold text-[#F5F7FC] active:scale-[.98] disabled:opacity-50";
export const botonSuave = "flex h-14 w-full items-center justify-center gap-2 rounded-full bg-[#E7EEF6] text-[17px] font-bold text-[#12263F] active:scale-[.98] disabled:opacity-50";
export const tarjeta = "rounded-[20px] border border-[#12263F]/10 bg-white shadow-[0_2px_10px_rgba(18,38,63,.04)]";
export const campo = "h-14 w-full rounded-2xl border border-[#12263F]/15 bg-white px-4 text-[16px] font-semibold text-[#12263F] placeholder:font-medium placeholder:text-[#4A5B73] focus:outline-none focus:ring-2 focus:ring-[#12263F]";

export function Etiqueta({ children }: { children: React.ReactNode }) {
  return <p className="mb-2 mt-5 text-[14px] font-bold text-[#4A5B73]">{children}</p>;
}

export function Opcion({ activo, onClick, children, sub }: { activo: boolean; onClick: () => void; children: React.ReactNode; sub?: string }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={activo}
      className={`flex w-full items-center gap-3 rounded-2xl border px-4 py-3 text-left ${activo ? "border-[#2B4BF2] bg-[#E6EEFF]" : "border-[#12263F]/12 bg-white"}`}>
      <span aria-hidden="true" className={`grid h-6 w-6 flex-none place-items-center rounded-full border-2 ${activo ? "border-[#2B4BF2] bg-[#2B4BF2] text-white" : "border-[#12263F]/30"}`}>{activo && <Icon name="check" size={14} stroke={3} />}</span>
      <span className="min-w-0 flex-1"><span className="block text-[16px] font-bold leading-tight">{children}</span>{sub && <span className="mt-0.5 block text-[13px] text-[#4A5B73]">{sub}</span>}</span>
    </button>
  );
}

export function Pildora({ activa, onClick, children }: { activa: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button type="button" onClick={onClick} aria-pressed={activa} className={`h-11 rounded-full px-4 text-[14px] font-bold ${activa ? "bg-[#12263F] text-[#F5F7FC]" : "bg-[#E7EEF6] text-[#12263F]"}`}>{children}</button>;
}

export function Error({ texto }: { texto: string | null }) {
  return texto ? <p role="alert" className="mt-3 rounded-2xl bg-[#FFE1D5] px-4 py-3 text-sm font-bold text-[#12263F]">{texto}</p> : null;
}

export function Gesto({ nombre, tam = 96 }: { nombre: "buscando" | "en-llamada" | "escucha" | "listo"; tam?: number }) {
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={`/marca/porfa-gesto-${nombre}.svg`} alt="" width={tam} height={tam} className="block flex-none" />;
}
