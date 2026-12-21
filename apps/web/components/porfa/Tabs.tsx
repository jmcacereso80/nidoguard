"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Icon } from "@/components/Icon";

const ITEMS = [
  { href: "/inicio", nombre: "Inicio", icono: "home" },
  { href: "/pendientes", nombre: "Pendientes", icono: "tareas" },
  { href: "/calendario", nombre: "Calendario", icono: "calendar" },
];

/** Las 3 pestañas de abajo. Las pantallas que la llevan dejan espacio abajo (pb-28). */
export function Tabs() {
  const ruta = usePathname();
  return (
    <nav aria-label="Secciones" className="fixed inset-x-0 bottom-0 z-30 mx-auto flex w-full max-w-md border-t border-[#12263F]/8 bg-white px-3 pb-[max(22px,env(safe-area-inset-bottom))] pt-1.5">
      {ITEMS.map((t) => {
        const activa = ruta.startsWith(t.href);
        return (
          <Link key={t.href} href={t.href} aria-current={activa ? "page" : undefined}
            className={`flex min-h-14 flex-1 flex-col items-center justify-center gap-[3px] text-[12px] font-bold ${activa ? "text-[#2B4BF2]" : "text-[#4A5B73]"}`}>
            <Icon name={t.icono} size={24} stroke={activa ? 2.2 : 2} />
            <span>{t.nombre}</span>
          </Link>
        );
      })}
    </nav>
  );
}
