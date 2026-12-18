"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { CargandoBarra } from "@/components/CargandoBarra";
import { Arranque } from "@/components/Arranque";
import { Avisos } from "@/components/porfa/Avisos";

// Si el servidor tiene una version mas nueva que la que esta abierta, se recarga la app una vez.
// Asi no hace falta borrar los datos del sitio para ver los cambios.
function revisarVersion() {
  const actual = process.env.NEXT_PUBLIC_APP_VERSION;
  if (!actual) return;
  fetch(`/version?t=${Date.now()}`, { cache: "no-store" })
    .then((r) => r.json())
    .then(({ version }) => {
      const clave = `ng:recargado:${version}`;
      if (version && version !== actual && !sessionStorage.getItem(clave)) {
        sessionStorage.setItem(clave, "1");
        location.reload();
      }
    })
    .catch(() => {});
}

export default function Providers({ children }: { children: React.ReactNode }) {
  const [qc] = useState(() => new QueryClient({ defaultOptions: { queries: { retry: (n: number, e: unknown) => n < 1 && (e as { status?: number })?.status !== 401, retryDelay: 500, staleTime: 15_000 } } }));
  useEffect(() => {
    revisarVersion();
    const alVolver = () => { if (document.visibilityState === "visible") revisarVersion(); };
    const alMostrar = (e: PageTransitionEvent) => { if (e.persisted) revisarVersion(); };  // al volver de la memoria del navegador (iPhone)
    document.addEventListener("visibilitychange", alVolver);
    window.addEventListener("pageshow", alMostrar);
    window.addEventListener("focus", alVolver);
    return () => { document.removeEventListener("visibilitychange", alVolver); window.removeEventListener("pageshow", alMostrar); window.removeEventListener("focus", alVolver); };
  }, []);
  return <QueryClientProvider client={qc}><CargandoBarra /><Arranque />{children}<Avisos /></QueryClientProvider>;
}
