"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@clerk/nextjs";
import { useQuery } from "@tanstack/react-query";
import { Agenda } from "@/components/porfa/Agenda";
import { Pantalla } from "@/components/porfa/ui";
import { useApi } from "@/lib/api";
import { Hoy } from "@/lib/porfa";

/** Calendario completo: Día, Semana y Mes. En Inicio solo se ve la tira de la semana. */
export default function Calendario() {
  const { isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const api = useApi();
  useEffect(() => { if (isLoaded && !isSignedIn) router.replace("/sign-in"); }, [isLoaded, isSignedIn, router]);
  const hoy = useQuery({ queryKey: ["hoy"], queryFn: () => api<Hoy>("/hoy", { quiet: true }), enabled: isLoaded && !!isSignedIn, retry: false });
  return (
    <Pantalla titulo="Calendario" atras="/inicio">
      {hoy.isPending ? <div aria-hidden="true" className="h-40 animate-pulse rounded-[26px] bg-[#E7EEF6]" /> : <Agenda agenda={hoy.data?.agenda ?? []} conTitulo={false} />}
    </Pantalla>
  );
}
