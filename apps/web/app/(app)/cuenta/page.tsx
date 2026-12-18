"use client";
import Link from "next/link";
import { useClerk } from "@clerk/nextjs";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Pantalla, tarjeta } from "@/components/porfa/ui";
import { Me, useApi } from "@/lib/api";
import { Familiar, Preferencias } from "@/lib/porfa";

const TOPES = [300, 500, 800, 1500, 3000];

function Fila({ href, icono, titulo, sub }: { href: string; icono: string; titulo: string; sub?: string }) {
  return (
    <Link href={href} className="flex items-center gap-3 px-4 py-3.5">
      <span aria-hidden="true" className="grid h-10 w-10 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name={icono} size={20} /></span>
      <span className="min-w-0 flex-1"><span className="block text-[16px] font-bold">{titulo}</span>{sub && <span className="block truncate text-[13px] text-[#4A5B73]">{sub}</span>}</span>
      <Icon name="chevron" size={18} />
    </Link>
  );
}

export default function CuentaPantalla() {
  const api = useApi();
  const qc = useQueryClient();
  const { signOut } = useClerk();
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me") });
  const prefs = useQuery({ queryKey: ["prefs"], queryFn: () => api<Preferencias>("/preferencias") });
  const guardar = useMutation({ mutationFn: (p: Partial<Preferencias>) => api("/preferencias", { method: "PUT", body: JSON.stringify(p) }), onSuccess: () => qc.invalidateQueries({ queryKey: ["prefs"] }) });
  const familia = useQuery({ queryKey: ["familia"], queryFn: () => api<Familiar[]>("/familia") });
  const p = prefs.data;
  const interruptor = (k: "recordar_dia_antes" | "recordar_hora_antes", t: string) => (
    <button role="switch" aria-checked={!!p?.[k]} onClick={() => guardar.mutate({ [k]: !p?.[k] })} className="flex w-full items-center gap-3 px-4 py-3.5 text-left">
      <span className="flex-1 text-[16px] font-bold">{t}</span>
      <span aria-hidden="true" className={`flex h-7 w-12 items-center rounded-full p-0.5 ${p?.[k] ? "bg-[#2B4BF2]" : "bg-[#C9D3E0]"}`}><span className={`h-6 w-6 rounded-full bg-white transition-transform ${p?.[k] ? "translate-x-5" : ""}`} /></span>
    </button>
  );
  const props = me.data?.home?.properties ?? [];
  return (
    <Pantalla titulo="Mi cuenta" atras="/inicio">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">{me.data?.user.email}</p>
      <Link href="/hogar/datos?volver=/cuenta" className={`${tarjeta} mt-4 flex items-center gap-3 px-4 py-3.5`}>
        <span aria-hidden="true" className="grid h-11 w-11 flex-none place-items-center rounded-full bg-[#C9DCFF]"><Icon name="user" size={22} /></span>
        <span className="min-w-0 flex-1"><span className="block text-[17px] font-bold">Mis datos</span><span className="block truncate text-[13px] text-[#4A5B73]">{me.data?.user.first_name ? [[me.data.user.first_name, me.data.user.last_name].filter(Boolean).join(" "), me.data.user.gender ? ({ mujer: "Mujer", hombre: "Hombre", no_binario: "No binario", prefiero_no_decir: "" } as Record<string, string>)[me.data.user.gender] : ""].filter(Boolean).join(" · ") : "Agrega tu nombre, sexo y edad"}</span></span>
        <Icon name="chevron" size={18} />
      </Link>
      <Link href="/familia" className={`${tarjeta} mt-4 flex items-center gap-3 px-4 py-3.5`}>
        <span aria-hidden="true" className="grid h-11 w-11 flex-none place-items-center rounded-full bg-[#FFD3C2]"><Icon name="heart" size={22} /></span>
        <span className="min-w-0 flex-1"><span className="block text-[17px] font-bold">Mi familia y mis mascotas</span><span className="block truncate text-[13px] text-[#4A5B73]">{familia.data?.length ? familia.data.map((f) => f.nombre).join(", ") : "Agrega a tu familia y a tu perro"}</span></span>
        <Icon name="chevron" size={18} />
      </Link>
      <h2 className="mb-2 mt-5 text-[20px] font-bold">Tus direcciones</h2>
      <div className={`${tarjeta} divide-y divide-[#12263F]/8`}>
        {props.map((x) => <Link key={x.id} href="/hogar" className="flex items-center gap-3 px-4 py-3.5"><Icon name="pin" size={20} /><span className="flex-1 text-[16px] font-bold">{x.name}</span><Icon name="chevron" size={18} /></Link>)}
        <Link href="/hogar" className="flex items-center gap-3 px-4 py-3.5 text-[16px] font-bold text-[#2B4BF2]"><Icon name="plus" size={20} />Agregar dirección</Link>
      </div>
      <h2 className="mb-2 mt-6 text-[20px] font-bold">Recordatorios</h2>
      <div className={`${tarjeta} divide-y divide-[#12263F]/8`}>{interruptor("recordar_dia_antes", "Un día antes")}{interruptor("recordar_hora_antes", "Una hora antes")}</div>
      <h2 className="mb-2 mt-6 text-[20px] font-bold">Te pregunto antes de gastar más de</h2>
      <div className="flex flex-wrap gap-2">{TOPES.map((t) => <button key={t} aria-pressed={p?.tope_gasto === t} onClick={() => guardar.mutate({ tope_gasto: t })} className={`h-11 rounded-full px-4 text-[15px] font-bold ${p?.tope_gasto === t ? "bg-[#12263F] text-[#F5F7FC]" : "bg-[#E7EEF6]"}`}>${t.toLocaleString("es-MX")}</button>)}</div>
      <div className={`${tarjeta} mt-6 divide-y divide-[#12263F]/8`}>
        <Fila href="/contactos" icono="user" titulo="Contactos de confianza" />
        <Fila href="/plan" icono="star" titulo="Mi plan" />
        <Fila href="/saldo" icono="wallet" titulo="Mis créditos" />
        <Fila href="/inicio?tutorial=1" icono="info" titulo="Ver el recorrido de Porfa" />
      </div>
      <button className="mt-6 h-12 rounded-full text-[15px] font-bold text-[#4A5B73]" onClick={() => signOut({ redirectUrl: "/sign-in" })}>Cerrar sesión</button>
    </Pantalla>
  );
}
