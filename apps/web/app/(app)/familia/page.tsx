"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Error as Aviso, Etiqueta, Pantalla, Pildora, boton, campo, tarjeta } from "@/components/porfa/ui";
import { ApiError, useApi } from "@/lib/api";
import { Familiar } from "@/lib/porfa";

type B = { clase: "persona" | "mascota"; nombre: string; detalle: string; raza: string; edad: string; notas: string };

export default function FamiliaPantalla() {
  const api = useApi();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["familia"], queryFn: () => api<Familiar[]>("/familia") });
  const [b, setB] = useState<B | null>(null);
  const [error, setError] = useState<string | null>(null);
  const guardar = useMutation({
    mutationFn: (x: B) => api("/familia", { method: "POST", body: JSON.stringify({ ...x, detalle: x.detalle || null, raza: x.raza || null, edad: x.edad || null, notas: x.notas || null }) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["familia"] }); setB(null); setError(null); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude guardarlo."),
  });
  const quitar = useMutation({ mutationFn: (id: string) => api(`/familia/${id}`, { method: "DELETE" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["familia"] }) });

  if (b) return (
    <Pantalla titulo={b.clase === "mascota" ? "Agrega a tu mascota" : "Agrega a alguien"} atras="#">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Así sé para quién pedir y qué datos dar.</p>
      <div className="mt-4 flex gap-2"><Pildora activa={b.clase === "persona"} onClick={() => setB({ ...b, clase: "persona" })}>Persona</Pildora><Pildora activa={b.clase === "mascota"} onClick={() => setB({ ...b, clase: "mascota" })}>Mascota</Pildora></div>
      <Etiqueta>Nombre</Etiqueta><input aria-label="Nombre" className={campo} value={b.nombre} onChange={(e) => setB({ ...b, nombre: e.target.value })} />
      <Etiqueta>{b.clase === "mascota" ? "Especie" : "Parentesco"}</Etiqueta><input aria-label="Detalle" className={campo} placeholder={b.clase === "mascota" ? "Perro, gato…" : "Mi hijo, mi mamá…"} value={b.detalle} onChange={(e) => setB({ ...b, detalle: e.target.value })} />
      {b.clase === "mascota" && (<><Etiqueta>Raza (opcional)</Etiqueta><input aria-label="Raza" className={campo} value={b.raza} onChange={(e) => setB({ ...b, raza: e.target.value })} /></>)}
      <Etiqueta>Edad (opcional)</Etiqueta><input aria-label="Edad" className={campo} value={b.edad} onChange={(e) => setB({ ...b, edad: e.target.value })} />
      <Etiqueta>Notas (opcional)</Etiqueta><textarea aria-label="Notas" rows={2} className={`${campo} h-auto py-3`} value={b.notas} onChange={(e) => setB({ ...b, notas: e.target.value })} />
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-2 pt-6"><button className={boton} disabled={!b.nombre.trim() || guardar.isPending} onClick={() => guardar.mutate(b)}>Guardar</button><button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setB(null)}>Cancelar</button></div>
    </Pantalla>
  );
  return (
    <Pantalla titulo="Tu familia" atras="/cuenta">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Personas y mascotas para quienes pides cosas.</p>
      <ul className="mt-4 flex flex-col gap-2">
        {(q.data ?? []).map((f) => (
          <li key={f.id} className={`${tarjeta} flex items-center gap-3 px-4 py-3`}>
            <span aria-hidden="true" className="grid h-11 w-11 flex-none place-items-center rounded-full bg-[#E7EEF6]"><Icon name={f.clase === "mascota" ? "heart" : "user"} size={20} /></span>
            <span className="min-w-0 flex-1"><span className="block text-[17px] font-bold">{f.nombre}</span><span className="block truncate text-[13px] text-[#4A5B73]">{[f.detalle, f.raza, f.edad].filter(Boolean).join(" · ")}</span></span>
            <button aria-label={`Quitar a ${f.nombre}`} className="p-2 text-[#4A5B73]" onClick={() => quitar.mutate(f.id)}><Icon name="x" size={18} /></button>
          </li>
        ))}
        {q.isSuccess && !q.data.length && <li className="text-[15px] text-[#4A5B73]">Todavía no hay nadie. Agrégalos para pedir cosas para ellos.</li>}
      </ul>
      <button className={`${boton} mt-auto`} onClick={() => setB({ clase: "persona", nombre: "", detalle: "", raza: "", edad: "", notas: "" })}><Icon name="plus" size={20} />Agregar</button>
    </Pantalla>
  );
}
