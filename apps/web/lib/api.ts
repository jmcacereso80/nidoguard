"use client";
import { useAuth } from "@clerk/nextjs";
import { useCallback, useRef } from "react";
import { busyEnd, busyStart } from "@/lib/busy";

// Por defecto la API va por el mismo host, bajo /api (ver rewrites en next.config.ts).
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

export class ApiError extends Error {
  constructor(public status: number, message: string, public info?: { codigo?: string; faltan?: number; saldo?: number; [k: string]: unknown }) { super(message); }
}

export function useApi() {
  const { getToken, isLoaded } = useAuth();
  // Clerk tarda en cargar. Si se pide antes, la consulta sale sin sesion, la API responde 401 y se repite 1 s despues.
  const listo = useRef(isLoaded);
  listo.current = isLoaded;
  return useCallback(async <T,>(path: string, init: RequestInit & { quiet?: boolean } = {}): Promise<T> => {
    const { quiet, ...resto } = init;
    if (!quiet) busyStart();   // "quiet": consultas de fondo (actualizar solas) no muestran "Cargando…"
    try { return await llamar<T>(path, resto); } finally { if (!quiet) busyEnd(); }
  }, [getToken]);   // eslint-disable-line react-hooks/exhaustive-deps
  async function llamar<T>(path: string, init: RequestInit): Promise<T> {
    for (let i = 0; !listo.current && i < 200; i++) await new Promise((r) => setTimeout(r, 25));  // hasta 5 s
    const token = await getToken();
    const res = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...init.headers },
    });
    if (!res.ok) {
      let msg: unknown = "Algo salió mal. Inténtalo de nuevo.";
      try { msg = (await res.json()).detail ?? msg; } catch {}
      // Los avisos de plan y saldo (402) llegan con un codigo y un mensaje listo para mostrar.
      if (msg && typeof msg === "object" && !Array.isArray(msg) && typeof (msg as { mensaje?: unknown }).mensaje === "string")
        throw new ApiError(res.status, (msg as { mensaje: string }).mensaje, msg as ApiError["info"]);
      throw new ApiError(res.status, typeof msg === "string" ? msg : "Revisa los datos e inténtalo de nuevo.");
    }
    // 204 (sin contenido, p. ej. al eliminar) no tiene JSON que leer.
    if (res.status === 204) return undefined as T;
    return res.json() as Promise<T>;
  }
}

export type HomeAddress = { street: string | null; colony: string | null; postal_code: string | null; city: string | null; state: string | null; search_radius_km: number; complete: boolean; is_primary: boolean };
export type HomeProperty = { id: string; name: string; address?: HomeAddress; assets_count?: number };
export type Home = { id: string; name: string; properties: HomeProperty[] };
export type Me = { user: { id: string; email: string | null; name: string | null; first_name: string | null; last_name: string | null; phone: string | null; gender?: string | null; birth_date?: string | null }; home: Home | null; suggested_spaces: string[] };
export type Space = { id: string; name: string; icon: string | null; property_id: string };
export type ServiceContacts = { maker: { name: string | null; phone: string | null } | null; store: { name: string | null; phone: string | null; until: string | null; active: boolean } | null };
export type Asset = { id: string; name: string; status: string; brand: string | null; model: string | null; serial: string | null; category: string | null; space_id: string | null; service_contacts?: ServiceContacts };
export type Kit = { id: string; status: string; tags_total: number; tags_used: number };
