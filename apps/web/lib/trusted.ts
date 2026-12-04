"use client";
import { useQuery } from "@tanstack/react-query";
import { useApi } from "@/lib/api";

// Técnicos de confianza: los que la persona ya conoce. Se les pide la cotización directo, sin verificarlos.
import type { Tecnico } from "./trustedUtil";
export type { Tecnico };
export type TecnicoForm = { name: string; phone: string; is_whatsapp: boolean; asset_ids: string[] };

export function useTecnicos() {
  const api = useApi();
  return useQuery({ queryKey: ["trusted"], queryFn: () => api<{ providers: Tecnico[]; max: number }>("/trusted-providers") });
}

export { TEXTO_CONFIANZA, queAtienden, telefonoBonito } from "./trustedUtil";
