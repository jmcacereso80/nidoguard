"use client";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Error as Aviso, Etiqueta, Pantalla, Pildora, boton, botonSuave, campo, tarjeta } from "@/components/porfa/ui";
import { BuscarNumero, Canal, Obligatorio, TipoDeNumero } from "@/components/porfa/Numero";
import { ApiError, useApi } from "@/lib/api";
import { CATALOGO_BASE, CATEGORIAS, Categoria, Contacto, Contactos } from "@/lib/porfa";

type Borrador = { id?: string;  categoria: Categoria; tipo: string; nombre: string; pais: "MX" | "CO"; telefono: string; canal: Canal | null; con_quien: string; notas: string };

export default function ContactosPantalla() {
  const api = useApi();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["contactos"], queryFn: () => api<Contactos>("/contactos") });
  const [abierta, setAbierta] = useState<Categoria | null>("citas");
  const [b, setB] = useState<Borrador | null>(null);
  const [otro, setOtro] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [verId, setVerId] = useState<string | null>(null);
  const [confirmar, setConfirmar] = useState(false);
  const guardar = useMutation({
    // Con id se edita el contacto que ya existe; sin id se crea uno nuevo.
    mutationFn: ({ id, ...x }: Borrador) => !x.canal ? Promise.reject(new ApiError(422, "Dime si es WhatsApp o teléfono normal.")) : id
      ? api<Contacto>(`/contactos/${id}`, { method: "PATCH", body: JSON.stringify({ ...x, con_quien: x.con_quien.trim(), notas: x.notas.trim() }) })
      : api<Contacto>("/contactos", { method: "POST", body: JSON.stringify({ ...x, con_quien: x.con_quien || null, notas: x.notas || null }) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contactos"] }); setB(null); setOtro(false); setError(null); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude guardarlo."),
  });
  const quitar = useMutation({ mutationFn: (id: string) => api(`/contactos/${id}`, { method: "DELETE" }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["contactos"] }); setVerId(null); setConfirmar(false); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude eliminarlo.") });
  const nuevo = (categoria: Categoria, tipo: string, esOtro = false) => { setB({ categoria, tipo, nombre: "", pais: "MX", telefono: "", canal: null, con_quien: "", notas: "" }); setOtro(esOtro); setError(null); };

  const todosTel = new Map((q.data?.contactos ?? []).map((x) => [x.id, x.telefono]));
  const faltaB = b ? [!b.tipo.trim() && "el tipo", !b.nombre.trim() && "el nombre", b.telefono.replace(/\D/g, "").length < 10 && "el teléfono (10 dígitos)", !b.canal && "si es WhatsApp o teléfono normal"].filter(Boolean) as string[] : [];
  if (b) return (
    <Pantalla titulo={b.id ? "Editar contacto" : otro ? "Otro contacto" : `Agrega tu ${b.tipo.toLowerCase()}`} atras={() => { setB(null); setOtro(false); setError(null); }}>
      <p className="-mt-2 text-[15px] text-[#4A5B73]">{b.id ? "Cambia lo que quieras y guarda." : "Cuando me pidas algo, le escribo primero aquí."}</p>
      {(otro || b.id) && <><Etiqueta>Tipo</Etiqueta><input aria-label="Tipo" className={campo} placeholder="Ej. Abogado" value={b.tipo} onChange={(e) => setB({ ...b, tipo: e.target.value })} />
        <Etiqueta>¿En cuál va?</Etiqueta><div className="flex flex-wrap gap-2">{CATEGORIAS.map((c) => <Pildora key={c.id} activa={b.categoria === c.id} onClick={() => setB({ ...b, categoria: c.id })}>{c.nombre}</Pildora>)}</div></>}
      <Etiqueta>Nombre<Obligatorio /></Etiqueta><input aria-label="Nombre" className={campo} value={b.nombre} onChange={(e) => setB({ ...b, nombre: e.target.value })} />
      <Etiqueta>País</Etiqueta><div className="flex gap-2"><Pildora activa={b.pais === "MX"} onClick={() => setB({ ...b, pais: "MX" })}>México +52</Pildora><Pildora activa={b.pais === "CO"} onClick={() => setB({ ...b, pais: "CO" })}>Colombia +57</Pildora></div>
      <Etiqueta>Teléfono (10 dígitos)<Obligatorio /></Etiqueta><input aria-label="Teléfono" inputMode="tel" className={campo} placeholder="Ej. 55 1234 5678" value={b.telefono} onChange={(e) => setB({ ...b, telefono: e.target.value })} />
      <TipoDeNumero telefono={b.telefono} pais={b.pais} canal={b.canal} guardado={b.id ? todosTel.get(b.id) : undefined} onCanal={(c) => setB((x) => (x ? { ...x, canal: c } : x))} />
      {!b.id && <BuscarNumero nombre={b.nombre} onElegir={(l) => setB((x) => (x ? { ...x, nombre: x.nombre.trim() || l.nombre, telefono: l.telefono.replace(/\D/g, "").slice(-10), pais: "MX", canal: l.canal ?? x.canal } : x))} />}
      <Etiqueta>¿Con quién pides? (opcional)</Etiqueta><input aria-label="Con quién" className={campo} placeholder="Ej. con María" value={b.con_quien} onChange={(e) => setB({ ...b, con_quien: e.target.value })} />
      <Etiqueta>Notas para Porfa (opcional)</Etiqueta><textarea aria-label="Notas" rows={2} className={`${campo} h-auto py-3`} placeholder="Ej. siempre gelish, en la tarde" value={b.notas} onChange={(e) => setB({ ...b, notas: e.target.value })} />
      <p className="mt-4 rounded-2xl bg-[#E6EEFF] p-3 text-[14px]">Así me presento: “Hola, le escribo de parte de tu nombre.” Siempre digo que voy de tu parte.</p>
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-2 pt-6">{faltaB.length > 0 && <p role="status" className="text-center text-[14px] font-semibold text-[#4A5B73]">Falta: {faltaB.join(", ")}.</p>}<button className={boton} disabled={faltaB.length > 0 || guardar.isPending} onClick={() => guardar.mutate(b)}>Guardar</button><button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => { setB(null); setOtro(false); setError(null); }}>Cancelar</button></div>
    </Pantalla>
  );

  const todos = q.data?.contactos ?? [];
  const ver = todos.find((x) => x.id === verId);
  const lada = (x: Contacto) => { const d = x.telefono.replace(/\D/g, ""); const n = d.slice(-10); return `${x.pais === "CO" ? "+57" : "+52"} ${n.slice(0, 3)} ${n.slice(3, 6)} ${n.slice(6)}`; };
  if (ver) return (
    <Pantalla titulo={ver.nombre} atras={() => { setVerId(null); setConfirmar(false); setError(null); }}>
      <p className="-mt-2 text-[15px] text-[#4A5B73]">{ver.tipo} · {CATEGORIAS.find((c) => c.id === ver.categoria)?.nombre}</p>
      <div className={`${tarjeta} mt-4 divide-y divide-[#12263F]/8`}>
        {([["Nombre", ver.nombre], ["Tipo", ver.tipo], ["Categoría", CATEGORIAS.find((c) => c.id === ver.categoria)?.nombre ?? ""], ["Teléfono", lada(ver)], ["País", ver.pais === "CO" ? "Colombia" : "México"],
          ["Tipo de número", ver.canal === "llamada" ? "Teléfono normal (se le llama)" : "WhatsApp"], ["Con quién pides", ver.con_quien ?? "—"], ["Notas", ver.notas ?? "—"]] as const).map(([k, v]) => (
          <div key={k} className="px-4 py-3"><p className="text-[13px] text-[#4A5B73]">{k}</p><p className="mt-0.5 whitespace-pre-line break-words text-[17px] font-bold">{v}</p></div>
        ))}
      </div>
      <Aviso texto={error} />
      {!confirmar ? (
        <div className="mt-auto flex flex-col gap-2 pt-6">
          <button className={boton} onClick={() => { setError(null); setB({ id: ver.id, categoria: ver.categoria, tipo: ver.tipo, nombre: ver.nombre, pais: ver.pais, telefono: ver.telefono.replace(/\D/g, "").slice(-10), canal: ver.canal, con_quien: ver.con_quien ?? "", notas: ver.notas ?? "" }); }}>Editar</button>
          <button className="h-11 text-[15px] font-bold text-[#C4302B]" onClick={() => setConfirmar(true)}>Eliminar contacto</button>
        </div>
      ) : (
        <div className="mt-auto pt-6">
          <p className="text-[16px] font-bold">¿Eliminar a {ver.nombre}?</p>
          <p className="mt-1 text-[14px] text-[#4A5B73]">Ya no le escribiré por ti. No se puede deshacer.</p>
          <div className="mt-3 flex flex-col gap-2">
            <button className={`${boton} !bg-[#C4302B]`} disabled={quitar.isPending} onClick={() => quitar.mutate(ver.id)}>Sí, eliminar</button>
            <button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setConfirmar(false)}>Cancelar</button>
          </div>
        </div>
      )}
    </Pantalla>
  );
  return (
    <Pantalla titulo="Tus contactos de confianza" atras="/inicio">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Porfa les escribe primero. Si no pueden, te busca otros cerca.</p>
      <div className="mt-4 flex flex-col gap-3">
        {CATEGORIAS.map((c) => {
          const tipos = q.data?.catalogo[c.id] ?? CATALOGO_BASE[c.id];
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
                      <span className="flex-1"><span className="block text-[14px] text-[#4A5B73]">{t}</span>{g.map((x) => <button key={x.id} aria-label={`Ver a ${x.nombre}`} className="flex min-h-11 w-full items-center gap-2 text-left text-[16px] font-bold" onClick={() => { setError(null); setVerId(x.id); }}>{x.nombre}{x.con_quien ? <span className="text-[13px] font-semibold text-[#4A5B73]">· {x.con_quien}</span> : null}<span className="ml-auto text-[#4A5B73]"><Icon name="chevron" size={16} /></span></button>)}</span>
                      {!g.length && <button className="h-9 rounded-full bg-[#E7EEF6] px-3 text-[13px] font-bold" onClick={() => nuevo(c.id, t)}>+ Agregar</button>}
                    </li>); })}
                  {mios.filter((x) => !tipos.includes(x.tipo)).map((x) => <li key={x.id}><button aria-label={`Ver a ${x.nombre}`} className="flex min-h-11 w-full items-center gap-2 py-2.5 text-left text-[16px] font-bold" onClick={() => { setError(null); setVerId(x.id); }}><span className="text-[13px] font-semibold text-[#4A5B73]">{x.tipo}</span>{x.nombre}<span className="ml-auto text-[#4A5B73]"><Icon name="chevron" size={16} /></span></button></li>)}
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
