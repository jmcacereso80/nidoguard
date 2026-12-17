"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Error as Aviso, Pantalla, boton, campo, tarjeta } from "@/components/porfa/ui";
import { ApiError, useApi } from "@/lib/api";
import { Encargo } from "@/lib/porfa";

// Bandeja interna: encargos que Porfa todavia ejecuta con una persona. Solo la ve el administrador.
export default function Operador() {
  const api = useApi();
  const qc = useQueryClient();
  const [texto, setTexto] = useState<Record<string, string>>({});
  const [inicio, setInicio] = useState<Record<string, string>>({});
  const [lugar, setLugar] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["operador"], queryFn: () => api<Encargo[]>("/operador/encargos"), retry: false, refetchInterval: 20000 });
  const fallo = (x: unknown) => setError(x instanceof ApiError ? x.message : "No se pudo.");
  const responder = useMutation({ mutationFn: (id: string) => api(`/operador/encargos/${id}/respuesta`, { method: "POST", body: JSON.stringify({ resumen: texto[id] ?? "" }) }), onSuccess: () => qc.invalidateQueries({ queryKey: ["operador"] }), onError: fallo });
  const listo = useMutation({ mutationFn: (id: string) => api(`/operador/encargos/${id}/listo`, { method: "POST", body: JSON.stringify({ titulo: texto[id] || "Cita agendada", inicio: inicio[id] ? new Date(inicio[id]).toISOString() : null, lugar: lugar[id] || null }) }), onSuccess: () => qc.invalidateQueries({ queryKey: ["operador"] }), onError: fallo });
  if (q.isError) return <Pantalla titulo="Operador" atras="/inicio"><p>Sin acceso.</p></Pantalla>;
  return (
    <Pantalla titulo="Encargos en curso" atras="/inicio">
      <Aviso texto={error} />
      <div className="flex flex-col gap-3">
        {(q.data ?? []).map((e) => (
          <section key={e.id} className={`${tarjeta} p-4`}>
            <p className="text-[13px] font-bold text-[#4A5B73]">{e.tipo} · {e.estado} · {e.modo}</p>
            <p className="text-[17px] font-bold">{e.titulo}</p>
            <p className="text-[14px]">{e.destino_nombre} {e.destino_telefono}</p>
            <textarea aria-label="Respuesta" rows={2} className={`${campo} mt-2 h-auto py-2`} placeholder="Lo que contestaron (para Enviar respuesta) o título final (para Marcar listo)" value={texto[e.id] ?? ""} onChange={(x) => setTexto({ ...texto, [e.id]: x.target.value })} />
            <input aria-label="Fecha y hora" type="datetime-local" className={`${campo} mt-2`} value={inicio[e.id] ?? ""} onChange={(x) => setInicio({ ...inicio, [e.id]: x.target.value })} />
            <input aria-label="Lugar" className={`${campo} mt-2`} placeholder="Lugar o dirección" value={lugar[e.id] ?? ""} onChange={(x) => setLugar({ ...lugar, [e.id]: x.target.value })} />
            <div className="mt-2 flex gap-2"><button className={`${boton} h-11 text-[15px]`} onClick={() => responder.mutate(e.id)}>Enviar respuesta</button><button className={`${boton} h-11 bg-[#12263F] text-[15px]`} onClick={() => listo.mutate(e.id)}>Marcar listo</button></div>
          </section>
        ))}
        {q.isSuccess && !q.data.length && <p className="text-[#4A5B73]">Nada pendiente.</p>}
      </div>
    </Pantalla>
  );
}
