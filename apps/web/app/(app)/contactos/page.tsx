"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Error as Aviso, Etiqueta, Pantalla, Pildora, boton, botonSuave, campo, tarjeta } from "@/components/porfa/ui";
import { ApiError, useApi } from "@/lib/api";
import Link from "next/link";
import { CATEGORIAS, Categoria, Contacto, Contactos, Familiar } from "@/lib/porfa";

type Borrador = { categoria: Categoria; tipo: string; nombre: string; pais: "MX" | "CO"; telefono: string; canal: "whatsapp" | "llamada"; con_quien: string; notas: string };

export default function ContactosPantalla() {
  const api = useApi();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["contactos"], queryFn: () => api<Contactos>("/contactos") });
  const familia = useQuery({ queryKey: ["familia"], queryFn: () => api<Familiar[]>("/familia") });
  const [abierta, setAbierta] = useState<Categoria | null>("citas");
  const [b, setB] = useState<Borrador | null>(null);
  const [otro, setOtro] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const guardar = useMutation({
    mutationFn: (x: Borrador) => api<Contacto>("/contactos", { method: "POST", body: JSON.stringify({ ...x, con_quien: x.con_quien || null, notas: x.notas || null }) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contactos"] }); setB(null); setError(null); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude guardarlo."),
  });
  const quitar = useMutation({ mutationFn: (id: string) => api(`/contactos/${id}`, { method: "DELETE" }), onSuccess: () => qc.invalidateQueries({ queryKey: ["contactos"] }) });
  const nuevo = (categoria: Categoria, tipo: string, esOtro = false) => { setB({ categoria, tipo, nombre: "", pais: "MX", telefono: "", canal: "whatsapp", con_quien: "", notas: "" }); setOtro(esOtro); setError(null); };

  if (b) return (
    <Pantalla titulo={otro ? "Otro contacto" : `Agrega tu ${b.tipo.toLowerCase()}`} atras="#">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Cuando me pidas algo, le escribo primero aquí.</p>
      {otro && <><Etiqueta>Tipo</Etiqueta><input aria-label="Tipo" className={campo} placeholder="Ej. Abogado" value={b.tipo} onChange={(e) => setB({ ...b, tipo: e.target.value })} /></>}
      <Etiqueta>Nombre</Etiqueta><input aria-label="Nombre" className={campo} value={b.nombre} onChange={(e) => setB({ ...b, nombre: e.target.value })} />
      <Etiqueta>País</Etiqueta><div className="flex gap-2"><Pildora activa={b.pais === "MX"} onClick={() => setB({ ...b, pais: "MX" })}>México +52</Pildora><Pildora activa={b.pais === "CO"} onClick={() => setB({ ...b, pais: "CO" })}>Colombia +57</Pildora></div>
      <Etiqueta>WhatsApp o teléfono</Etiqueta><input aria-label="Teléfono" inputMode="tel" className={campo} placeholder="10 dígitos" value={b.telefono} onChange={(e) => setB({ ...b, telefono: e.target.value })} />
      <Etiqueta>¿Cómo le escribo?</Etiqueta><div className="flex gap-2"><Pildora activa={b.canal === "whatsapp"} onClick={() => setB({ ...b, canal: "whatsapp" })}>WhatsApp</Pildora><Pildora activa={b.canal === "llamada"} onClick={() => setB({ ...b, canal: "llamada" })}>Llamada</Pildora></div>
      <Etiqueta>¿Con quién pides? (opcional)</Etiqueta><input aria-label="Con quién" className={campo} placeholder="Ej. con María" value={b.con_quien} onChange={(e) => setB({ ...b, con_quien: e.target.value })} />
      <Etiqueta>Notas para Porfa (opcional)</Etiqueta><textarea aria-label="Notas" rows={2} className={`${campo} h-auto py-3`} placeholder="Ej. siempre gelish, en la tarde" value={b.notas} onChange={(e) => setB({ ...b, notas: e.target.value })} />
      <p className="mt-4 rounded-2xl bg-[#E6EEFF] p-3 text-[14px]">Así me presento: “Hola, le escribo de parte de tu nombre.” Siempre digo que voy de tu parte.</p>
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-2 pt-6"><button className={boton} disabled={!b.nombre.trim() || !b.tipo.trim() || guardar.isPending} onClick={() => guardar.mutate(b)}>Guardar</button><button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setB(null)}>Cancelar</button></div>
    </Pantalla>
  );

  const todos = q.data?.contactos ?? [];
  return (
    <Pantalla titulo="Tus contactos de confianza" atras="/inicio">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Porfa les escribe primero. Si no pueden, te busca otros cerca.</p>
      <Link href="/familia" className={`${tarjeta} mt-4 flex items-center gap-3 px-4 py-3.5`}>
        <span aria-hidden="true" className="grid h-11 w-11 flex-none place-items-center rounded-full bg-[#FFD3C2]"><Icon name="heart" size={22} /></span>
        <span className="min-w-0 flex-1"><span className="block text-[17px] font-bold">Tu familia y tus mascotas</span><span className="block truncate text-[13px] text-[#4A5B73]">{familia.data?.length ? familia.data.map((f) => f.nombre).join(", ") : "Agrega a tu familia y a tu perro"}</span></span>
        <Icon name="chevron" size={18} />
      </Link>
      <div className="mt-4 flex flex-col gap-3">
        {CATEGORIAS.map((c) => {
          const tipos = q.data?.catalogo[c.id] ?? [];
          const mios = todos.filter((x) => x.categoria === c.id);
          const abiertaEsta = abierta === c.id;
          return (
            <section key={c.id} className={tarjeta}>
              <button className="flex w-full items-center gap-3 px-4 py-3.5 text-left" aria-expanded={abiertaEsta} onClick={() => setAbierta(abiertaEsta ? null : c.id)}>
                <span className="flex-1"><span className="block text-[20px] font-bold">{c.nombre}</span><span className="block text-[13px] text-[#4A5B73]">{mios.length} guardados de {tipos.length} tipos</span></span>
                <span className={abiertaEsta ? "rotate-180" : ""}><Icon name="down" size={20} /></span>
              </button>
              {abiertaEsta && (
                <ul className="border-t border-[#12263F]/8 px-4 pb-3">
                  {tipos.map((t) => { const g = mios.filter((x) => x.tipo === t); return (
                    <li key={t} className="flex items-center gap-3 border-b border-[#12263F]/6 py-2.5 last:border-0">
                      <span className="flex-1"><span className="block text-[14px] text-[#4A5B73]">{t}</span>{g.map((x) => <span key={x.id} className="flex items-center gap-2 text-[16px] font-bold">{x.nombre}{x.con_quien ? <span className="text-[13px] font-semibold text-[#4A5B73]">· {x.con_quien}</span> : null}<button aria-label={`Quitar a ${x.nombre}`} className="ml-auto p-1 text-[#4A5B73]" onClick={() => quitar.mutate(x.id)}><Icon name="x" size={16} /></button></span>)}</span>
                      {!g.length && <button className="h-9 rounded-full bg-[#E7EEF6] px-3 text-[13px] font-bold" onClick={() => nuevo(c.id, t)}>+ Agregar</button>}
                    </li>); })}
                  {mios.filter((x) => !tipos.includes(x.tipo)).map((x) => <li key={x.id} className="flex items-center gap-2 py-2.5 text-[16px] font-bold"><span className="text-[13px] font-semibold text-[#4A5B73]">{x.tipo}</span>{x.nombre}<button aria-label={`Quitar a ${x.nombre}`} className="ml-auto p-1 text-[#4A5B73]" onClick={() => quitar.mutate(x.id)}><Icon name="x" size={16} /></button></li>)}
                  <li className="pt-3"><button className={`${botonSuave} h-11 text-[15px]`} onClick={() => nuevo(c.id, "", true)}>+ Otro tipo de {c.nombre.toLowerCase()}</button></li>
                </ul>
              )}
            </section>
          );
        })}
      </div>
    </Pantalla>
  );
}
