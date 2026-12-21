"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@clerk/nextjs";
import { useQuery } from "@tanstack/react-query";
import { Logo } from "@/components/Logo";
import { Agenda } from "@/components/porfa/Agenda";
import { Tabs } from "@/components/porfa/Tabs";
import { useApi } from "@/lib/api";
import { Hoy } from "@/lib/porfa";

/** Pestaña Calendario: Lista (lo próximo), Semana y Mes. */
export default function Calendario() {
  const { isLoaded, isSignedIn } = useAuth();
  const router = useRouter();
  const api = useApi();
  useEffect(() => { if (isLoaded && !isSignedIn) router.replace("/sign-in"); }, [isLoaded, isSignedIn, router]);
  const hoy = useQuery({ queryKey: ["hoy"], queryFn: () => api<Hoy>("/hoy", { quiet: true }), enabled: isLoaded && !!isSignedIn, retry: false });
  return (
    <main className="mx-auto min-h-dvh w-full max-w-md bg-[#FBFCFE] px-5 pb-32 pt-6 text-[#12263F]">
      <div className="flex items-center"><Logo size={37} /></div>
      <h1 className="mb-4 mt-4 text-[34px] font-bold leading-[1.1] tracking-[-0.6px]">Calendario</h1>
      {hoy.isPending ? <div aria-hidden="true" className="h-40 animate-pulse rounded-[26px] bg-[#E7EEF6]" /> : <Agenda agenda={hoy.data?.agenda ?? []} conTitulo={false} />}
      <Tabs />
    </main>
  );
}
