"use client";
import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { useBusyCount } from "@/lib/busy";

// Aviso de "estoy trabajando": barra arriba y una pastilla "Cargando…".
// Sale al tocar un enlace (hasta que cambia la pantalla) o mientras hay consultas a la API en curso.
export function CargandoBarra() {
  const path = usePathname();
  const busy = useBusyCount();
  const [nav, setNav] = useState(false);
  const [visible, setVisible] = useState(false);
  const failsafe = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => { setNav(false); }, [path]);
  useEffect(() => {
    function alTocar(e: MouseEvent) {
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const a = (e.target as HTMLElement | null)?.closest?.("a");
      if (!a || a.target === "_blank" || a.hasAttribute("download")) return;
      const url = new URL(a.href, location.href);
      if (url.origin !== location.origin || (url.pathname === location.pathname && url.search === location.search)) return;
      setNav(true);
      if (failsafe.current) clearTimeout(failsafe.current);
      failsafe.current = setTimeout(() => setNav(false), 10_000);
    }
    document.addEventListener("click", alTocar, true);
    return () => document.removeEventListener("click", alTocar, true);
  }, []);

  const activo = nav || busy > 0;
  // Pequeña espera para que las cargas instantaneas no parpadeen.
  useEffect(() => {
    if (!activo) { setVisible(false); return; }
    // Al tocar un enlace sale casi de inmediato; una consulta a la API solo avisa si de verdad tarda.
    const t = setTimeout(() => setVisible(true), nav ? 120 : 1200);
    return () => clearTimeout(t);
  }, [activo]);

  if (!visible) return null;
  return (
    <div role="status" aria-live="polite" className="pointer-events-none fixed inset-x-0 top-0 z-50">
      <div className="h-1 w-full overflow-hidden bg-navy/10"><div className="ng-barra h-1 w-1/3 rounded-full bg-[var(--ng-copper)]" /></div>
      <span className="mx-auto mt-2 flex w-fit items-center gap-2 rounded-full border border-white/70 bg-white/80 px-3.5 py-1.5 text-[13px] font-bold text-navy shadow-lg backdrop-blur-xl">
        <span className="ng-giro h-4 w-4 rounded-full border-2 border-navy/25 border-t-navy" aria-hidden="true" />Cargando…
      </span>
    </div>
  );
}
