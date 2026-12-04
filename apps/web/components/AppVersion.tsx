import { VERSION_APP } from "@/lib/release";

// Version de la app, solo al final de "Mi casa".
export function AppVersion({ className = "" }: { className?: string }) {
  return <p className={`pointer-events-none text-center text-[11px] tracking-wide ${className}`}>NidoGuard · versión {VERSION_APP}</p>;
}
