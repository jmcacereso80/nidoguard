"use client";
// Tipo de numero (WhatsApp o telefono normal) y "buscar el numero": van juntos en todos los lugares donde se da de alta un numero.
import { useEffect, useState } from "react";
import Link from "next/link";
import { useMutation } from "@tanstack/react-query";
import { Error as Aviso, Etiqueta, Pildora, campo, tarjeta } from "./ui";
import { ApiError, useApi } from "@/lib/api";
import { COSTO_BUSQUEDA, creditos } from "@/lib/billing";

export type Canal = "whatsapp" | "llamada";
export type Lugar = { nombre: string; telefono: string; direccion: string; calificacion: number | null; canal: Canal | null };
type Estado = "esperando" | "verificando" | Canal | "sin_saber";

const TEXTO: Record<Estado, string> = {
  esperando: "Escribe los 10 dígitos y Porfa revisa cuál es.",
  verificando: "Revisando el número…",
  whatsapp: "Porfa vio que tiene WhatsApp. Puedes cambiarlo si no es así.",
  llamada: "Ese número no tiene WhatsApp: Porfa le va a llamar. Puedes cambiarlo si no es así.",
  sin_saber: "No pude revisarlo ahora. Escoge tú.",
};

export function Obligatorio({ si = true }: { si?: boolean }) {
  return <span className="ml-2 rounded-full bg-[#E7EEF6] px-2 py-0.5 text-[11px] font-bold text-[#4A5B73]">{si ? "Obligatorio" : "Opcional"}</span>;
}

/** ¿WhatsApp o teléfono normal? Se escoge siempre. Al llegar a 10 dígitos Porfa lo revisa y deja la opción puesta (se puede cambiar). */
export function TipoDeNumero({ telefono, pais = "MX", canal, onCanal, guardado }: { telefono: string; pais?: "MX" | "CO"; canal: Canal | null; onCanal: (c: Canal) => void; guardado?: string }) {
  const api = useApi();
  const digitos = telefono.replace(/\D/g, "").slice(-10);
  const [estado, setEstado] = useState<Estado>("esperando");
  useEffect(() => {
    if (digitos.length < 10 || (guardado && digitos === guardado.replace(/\D/g, "").slice(-10))) { setEstado("esperando"); return; }  // un contacto que ya existe conserva su tipo hasta que cambie el numero
    if (pais !== "MX") { setEstado("sin_saber"); return; }
    let vivo = true;
    setEstado("verificando");
    api<{ canal: Canal | null }>("/numeros/verificar", { method: "POST", body: JSON.stringify({ pais, telefono: digitos }), quiet: true })
      .then((r) => { if (!vivo) return; if (r.canal) { onCanal(r.canal); setEstado(r.canal); } else setEstado("sin_saber"); })
      .catch(() => { if (vivo) setEstado("sin_saber"); });
    return () => { vivo = false; };
  }, [digitos, pais]);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <Etiqueta>¿Es WhatsApp o teléfono normal?<Obligatorio /></Etiqueta>
      <div className="flex gap-2" role="group" aria-label="Tipo de número">
        <Pildora activa={canal === "whatsapp"} onClick={() => onCanal("whatsapp")}>WhatsApp</Pildora>
        <Pildora activa={canal === "llamada"} onClick={() => onCanal("llamada")}>Teléfono normal</Pildora>
      </div>
      <p className="mt-2 text-[13px] text-[#4A5B73]" aria-live="polite">{canal && estado === "esperando" ? "Cambia el número y Porfa lo vuelve a revisar." : TEXTO[estado]}</p>
    </>
  );
}

/** "¿No tienes el número?": Porfa lo busca por medio crédito y solo cobra si lo encuentra. La persona confirma cuál es. */
export function BuscarNumero({ nombre, onElegir }: { nombre: string; onElegir: (l: Lugar) => void }) {
  const api = useApi();
  const [ciudad, setCiudad] = useState("Ciudad de México");
  const [res, setRes] = useState<{ lugares: Lugar[]; cobrado: number } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const buscar = useMutation({
    mutationFn: () => api<{ lugares: Lugar[]; cobrado: number }>("/contactos/buscar", { method: "POST", body: JSON.stringify({ nombre: nombre.trim(), ciudad: ciudad.trim() || undefined }) }),
    onMutate: () => { setError(null); setRes(null); },
    onSuccess: setRes,
    onError: (x) => setError(x instanceof ApiError ? x : new ApiError(0, "No pude buscar ahora. Inténtalo de nuevo.")),
  });
  const lista = nombre.trim().length >= 2;
  return (
    <section className={`${tarjeta} mt-4 p-4`} aria-label="Buscar el número">
      <p className="text-[16px] font-bold">¿No tienes el número?</p>
      <p className="mt-1 text-[14px] text-[#4A5B73]">Porfa lo busca por {creditos(COSTO_BUSQUEDA)}. Solo se cobra si lo encuentra.</p>
      <Etiqueta>Ciudad<Obligatorio /></Etiqueta>
      <input aria-label="Ciudad donde buscar" className={campo} value={ciudad} onChange={(e) => setCiudad(e.target.value)} />
      <button type="button" className="mt-3 flex h-12 w-full items-center justify-center rounded-full bg-[#E7EEF6] text-[16px] font-bold disabled:opacity-50" disabled={!lista || !ciudad.trim() || buscar.isPending} onClick={() => buscar.mutate()}>
        {buscar.isPending ? "Buscando…" : "Buscar el número"}
      </button>
      {!lista && <p className="mt-2 text-[13px] text-[#4A5B73]">Escribe arriba el nombre del lugar para buscarlo.</p>}
      <Aviso texto={error?.message ?? null} />
      {error?.status === 402 && <Link href="/saldo/recargar" className="mt-2 inline-flex h-11 items-center text-[15px] font-bold text-[#2B4BF2]">Recargar créditos</Link>}
      {res && !res.lugares.length && <p className="mt-3 text-[14px] font-semibold">No lo encontré. No se cobró nada. Revisa el nombre o la ciudad.</p>}
      {res && res.lugares.length > 0 && (
        <div className="mt-3 flex flex-col gap-2">
          <p className="text-[14px] font-semibold text-[#4A5B73]">¿Cuál es? {res.cobrado ? `Se cobró ${creditos(res.cobrado)}.` : ""}</p>
          {res.lugares.map((l) => (
            <button key={l.telefono} type="button" onClick={() => { onElegir(l); setRes(null); }} className="rounded-2xl border border-[#12263F]/12 bg-white p-3 text-left active:scale-[.99]">
              <span className="block text-[16px] font-bold">{l.nombre}</span>
              <span className="block text-[13px] text-[#4A5B73]">{l.direccion}{l.calificacion ? ` · ${l.calificacion} ★` : ""}</span>
              <span className="mt-1 block text-[13px] font-bold text-[#2B4BF2]">{l.canal === "llamada" ? "Teléfono normal" : l.canal === "whatsapp" ? "Tiene WhatsApp" : "Tipo por confirmar"} · Es este</span>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
