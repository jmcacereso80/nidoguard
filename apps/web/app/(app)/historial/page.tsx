"use client";
import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Error as Aviso, Pantalla, boton, botonSuave, tarjeta } from "@/components/porfa/ui";
import { ApiError, useApi } from "@/lib/api";
import { Encargo, diaLargo } from "@/lib/porfa";

const ESTADO: Record<string, string> = { borrador: "Borrador", preguntando: "En eso", respuesta: "Ya me contestaron", confirmando: "Confirmando", listo: "Listo", cancelado: "Cancelado" };

export default function Historial() {
  const api = useApi();
  const qc = useQueryClient();
  const [quitar, setQuitar] = useState<Encargo | null>(null);
  const [error, setError] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["encargos"], queryFn: () => api<Encargo[]>("/encargos") });
  const borrar = useMutation({
    mutationFn: (id: string) => api(`/encargos/${id}`, { method: "DELETE" }),
    onSuccess: () => { setQuitar(null); qc.invalidateQueries({ queryKey: ["encargos"] }); qc.invalidateQueries({ queryKey: ["hoy"] }); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude quitarlo. Inténtalo de nuevo."),
  });
  const lista = q.data ?? [];
  return (
    <Pantalla titulo="Mi historial" atras="/cuenta">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Lo que le has pedido a Porfa. Quita lo que no quieras ver aquí.</p>
      {q.isSuccess && lista.length === 0 && <p className="mt-8 text-center text-[16px] text-[#4A5B73]">Todavía no hay nada. Pídele algo a Porfa y aparece aquí.</p>}
      <div className="mt-4 flex flex-col gap-3">
        {lista.map((e) => (
          <div key={e.id} className={`${tarjeta} flex items-center gap-3 p-4`}>
            <Link href={`/encargo/${e.id}`} className="min-w-0 flex-1">
              <span className="block truncate text-[16px] font-bold">{e.titulo}</span>
              <span className="block truncate text-[13px] text-[#4A5B73]">{ESTADO[e.estado] ?? e.estado}{e.destino_nombre ? ` · ${e.destino_nombre}` : ""}{e.para ? ` · ${e.para}` : ""}</span>
              <span className="block text-[13px] text-[#4A5B73]">{diaLargo(e.inicio ?? e.creado)}</span>
            </Link>
            <button aria-label={`Quitar ${e.titulo} del historial`} className="h-10 flex-none rounded-full px-3 text-[14px] font-bold text-[#C4302B]" onClick={() => { setError(null); setQuitar(e); }}>Quitar</button>
          </div>
        ))}
      </div>
      <Aviso texto={error} />
      {quitar && (
        <div className="mt-auto pt-6">
          <p className="text-[16px] font-bold">¿Quitar «{quitar.titulo}» de tu historial?</p>
          <p className="mt-1 text-[14px] text-[#4A5B73]">{["preguntando", "confirmando"].includes(quitar.estado) ? "Todavía lo estoy atendiendo; si lo quitas, dejo de escribirle al negocio. " : ""}No se puede deshacer.</p>
          <div className="mt-3 flex flex-col gap-2">
            <button className={`${boton} !bg-[#C4302B]`} disabled={borrar.isPending} onClick={() => borrar.mutate(quitar.id)}>Sí, quitarlo</button>
            <button className={botonSuave} onClick={() => setQuitar(null)}>No, dejarlo</button>
          </div>
        </div>
      )}
    </Pantalla>
  );
}
