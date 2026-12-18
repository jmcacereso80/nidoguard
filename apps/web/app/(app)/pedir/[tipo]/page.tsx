"use client";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Error as Aviso, Etiqueta, Opcion, Pantalla, Pildora, boton, botonSuave, campo, tarjeta } from "@/components/porfa/ui";
import { ApiError, Me, useApi } from "@/lib/api";
import { CATALOGO_BASE, CATEGORIAS, CUANDO, Categoria, Contacto, Contactos, Encargo, Familiar, Preferencias, TIPOS, Tipo } from "@/lib/porfa";

type Otra = { categoria: Categoria; tipo: string; nombre: string; pais: "MX" | "CO"; telefono: string; canal: "whatsapp" | "llamada"; con_quien: string; notas: string };

type Destino = { modo: "contacto" | "busca" | "numero"; contactoId?: string; nombre?: string; telefono?: string };

function Pedir() {
  const { tipo: t } = useParams<{ tipo: string }>();
  const sp = useSearchParams();
  const router = useRouter();
  const api = useApi();
  const qc = useQueryClient();
  const def = TIPOS.find((x) => x.id === t) ?? TIPOS[0];
  const contactos = useQuery({ queryKey: ["contactos"], queryFn: () => api<Contactos>("/contactos") });
  const familia = useQuery({ queryKey: ["familia"], queryFn: () => api<Familiar[]>("/familia") });
  const prefs = useQuery({ queryKey: ["prefs"], queryFn: () => api<Preferencias>("/preferencias") });
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me") });

  const [rapido, setRapido] = useState(false);
  const [paso, setPaso] = useState(0);
  const [revisar, setRevisar] = useState(false);
  const [subtipo, setSubtipo] = useState<string | null>(null);
  const [que, setQue] = useState(sp.get("que") ?? "");
  const [para, setPara] = useState<string | null>(null);
  const [destino, setDestino] = useState<Destino | null>(null);
  const [cuando, setCuando] = useState("Lo antes posible");
  const [direccion, setDireccion] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [otra, setOtra] = useState<Otra | null>(null);
  useEffect(() => { if (prefs.data) setRapido(prefs.data.forma_pedir === "rapido"); }, [prefs.data]);

  const tipos = contactos.data?.catalogo[def.categoria] ?? CATALOGO_BASE[def.categoria];
  const delTipo = useMemo(() => (contactos.data?.contactos ?? []).filter((c) => c.categoria === def.categoria), [contactos.data, def.categoria]);
  const sugeridos = delTipo.filter((c) => !subtipo || c.tipo === subtipo);
  // Si ya tiene un contacto de confianza de ese tipo, queda escogido.
  useEffect(() => { if (!destino && subtipo && sugeridos.length) setDestino({ modo: "contacto", contactoId: sugeridos[0].id }); }, [subtipo]);  // eslint-disable-line react-hooks/exhaustive-deps
  const contacto = (contactos.data?.contactos ?? []).find((c) => c.id === destino?.contactoId);
  const lista = contacto && !delTipo.some((c) => c.id === contacto.id) ? [...delTipo, contacto] : delTipo;  // un contacto nuevo de otra categoria tambien se ve
  const lineaDestino = !destino ? "Escoge a quién le escribo" : destino.modo === "busca" ? "Porfa va a buscar y te enseña 3 opciones antes de contactar a nadie" :
    destino.modo === "numero" ? `Porfa le va a escribir a: ${destino.nombre || "ese número"} por WhatsApp` : `Porfa le va a escribir a: ${contacto?.nombre} por ${contacto?.canal === "llamada" ? "llamada" : "WhatsApp"}`;
  const familiar = (familia.data ?? []).find((f) => f.id === para);
  const conPara = def.id === "cita" || def.id === "servicio";
  const pasos = ["que", "quien", "cuando"];  // 3 pasos como en el lienzo; "¿Para quién?" va dentro del primero
  const actual = pasos[paso];
  const listoQue = que.trim().length >= 2 || !!subtipo;
  const puede = actual === "que" ? listoQue : actual === "quien" ? !!destino && (destino.modo !== "numero" || (destino.telefono ?? "").replace(/\D/g, "").length >= 10) : true;

  const guardarOtra = useMutation({
    mutationFn: (x: Otra) => api<Contacto>("/contactos", { method: "POST", body: JSON.stringify({ ...x, con_quien: x.con_quien || null, notas: x.notas || null }) }),
    onSuccess: (c) => { qc.invalidateQueries({ queryKey: ["contactos"] }); setSubtipo(c.tipo); setDestino({ modo: "contacto", contactoId: c.id }); setOtra(null); setError(null); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude guardarlo."),
  });

  async function cambiarForma(r: boolean) { setRapido(r); setRevisar(false); api("/preferencias", { method: "PUT", body: JSON.stringify({ forma_pedir: r ? "rapido" : "paso" }) }).then(() => qc.invalidateQueries({ queryKey: ["prefs"] })).catch(() => {}); }

  const crear = useMutation({
    mutationFn: (v: { modo: "porfa" | "yo" }) => api<Encargo>("/encargos", { method: "POST", body: JSON.stringify({
      tipo: def.id as Tipo, subtipo, que: (que.trim() || subtipo || def.nombre), familiar_id: para, cuando_texto: cuando,
      property_id: direccion ?? undefined, autorizo: true,
      modo: v.modo === "yo" ? "yo" : destino!.modo, contacto_id: destino?.contactoId, destino_nombre: destino?.nombre, destino_telefono: destino?.telefono }) }),
    onSuccess: (e) => { qc.invalidateQueries({ queryKey: ["hoy"] }); router.replace(`/encargo/${e.id}`); },
    onError: (x) => setError(x instanceof ApiError ? x.message : "No pude crear el encargo. Inténtalo de nuevo."),
  });

  const fila = (k: string, v: string, ir: () => void) => (
    <button type="button" onClick={ir} className="flex w-full items-center gap-3 border-b border-[#12263F]/8 py-3 text-left last:border-0">
      <span className="w-24 flex-none text-[13px] font-semibold text-[#4A5B73]">{k}</span><span className="flex-1 text-[16px] font-bold">{v}</span><Icon name="pencil" size={16} />
    </button>
  );

  const bloqueQue = (
    <>
      <Etiqueta>{def.titulo}</Etiqueta>
      <div className="flex flex-wrap gap-2">{tipos.map((x) => <Pildora key={x} activa={subtipo === x} onClick={() => { setSubtipo(subtipo === x ? null : x); setDestino(null); }}>{x}</Pildora>)}
        {subtipo && !tipos.includes(subtipo) && <Pildora activa onClick={() => { setSubtipo(null); setDestino(null); }}>{subtipo}</Pildora>}
        <Pildora activa={false} onClick={() => { setError(null); setOtra({ categoria: def.categoria, tipo: "", nombre: "", pais: "MX", telefono: "", canal: "whatsapp", con_quien: "", notas: "" }); }}>Otra</Pildora></div>
      <Etiqueta>{def.pregunta}</Etiqueta>
      <textarea value={que} onChange={(e) => setQue(e.target.value)} rows={3} maxLength={500} placeholder={def.placeholder} className={`${campo} h-auto py-3`} />
    </>
  );
  const bloquePara = (
    <>
      <Etiqueta>¿Para quién es?</Etiqueta>
      <div className="flex flex-wrap gap-2"><Pildora activa={para === null} onClick={() => setPara(null)}>Para mí</Pildora>
        {(familia.data ?? []).map((f) => <Pildora key={f.id} activa={para === f.id} onClick={() => setPara(f.id)}>{f.nombre}</Pildora>)}</div>
      <Link href="/familia" className="mt-3 inline-flex h-11 items-center gap-1 text-[14px] font-bold text-[#2B4BF2]"><Icon name="plus" size={16} />Agregar a mi familia o a mi mascota</Link>
    </>
  );
  const bloqueQuien = (
    <>
      <Etiqueta>¿A quién le escribo?</Etiqueta>
      <div className="flex flex-col gap-2">
        {lista.map((c) => <Opcion key={c.id} activo={destino?.contactoId === c.id} onClick={() => setDestino({ modo: "contacto", contactoId: c.id })} sub={`${c.tipo} · ${c.canal === "llamada" ? "Llamada" : "WhatsApp"}`}>{c.nombre}</Opcion>)}
        <Opcion activo={destino?.modo === "busca"} onClick={() => setDestino({ modo: "busca" })} sub="Te enseño 3 opciones antes de contactar a nadie. Cuesta 1 crédito.">Que Porfa busque</Opcion>
        <Opcion activo={destino?.modo === "numero"} onClick={() => setDestino({ modo: "numero", nombre: "", telefono: "" })} sub="Tú me das el número">Yo te doy el número</Opcion>
      </div>
      {destino?.modo === "numero" && (
        <div className="mt-3 flex flex-col gap-2">
          <input aria-label="Nombre del lugar" className={campo} placeholder="Nombre (opcional)" value={destino.nombre ?? ""} onChange={(e) => setDestino({ ...destino, nombre: e.target.value })} />
          <input aria-label="WhatsApp o teléfono" inputMode="tel" className={campo} placeholder="WhatsApp o teléfono (10 dígitos)" value={destino.telefono ?? ""} onChange={(e) => setDestino({ ...destino, telefono: e.target.value })} />
        </div>
      )}
      <p className="mt-4 text-[14px] font-semibold text-[#4A5B73]">{lineaDestino}</p>
      {!delTipo.length && <p className="mt-2 text-[13px] text-[#4A5B73]">¿Ya tienes un lugar de confianza? <Link href="/contactos" className="font-bold text-[#2B4BF2]">Agrégalo</Link> y le escribo primero a él.</p>}
    </>
  );
  const bloqueCuando = (
    <>
      <Etiqueta>¿Cuándo?</Etiqueta>
      <div className="flex flex-wrap gap-2">{CUANDO.map((x) => <Pildora key={x} activa={cuando === x} onClick={() => setCuando(x)}>{x}</Pildora>)}</div>
      <input aria-label="Día y hora" className={`${campo} mt-3`} placeholder="O escribe el día y la hora (ej. jueves en la tarde)" value={CUANDO.includes(cuando) ? "" : cuando} onChange={(e) => setCuando(e.target.value || "Lo antes posible")} />
      {(me.data?.home?.properties.length ?? 0) > 1 && (<><Etiqueta>¿Desde dónde?</Etiqueta><div className="flex flex-wrap gap-2">{me.data!.home!.properties.map((p) => <Pildora key={p.id} activa={direccion === p.id} onClick={() => setDireccion(p.id)}>{p.name}</Pildora>)}</div></>)}
    </>
  );

  const interruptor = (
    <div role="group" aria-label="Cómo quieres pedir" className="mb-1 flex rounded-full bg-[#E7EEF6] p-1 text-[14px] font-bold">
      {[["Paso a paso", false], ["Rápido", true]].map(([n, v]) => <button key={String(n)} type="button" aria-pressed={rapido === v} onClick={() => cambiarForma(v as boolean)} className={`h-10 flex-1 rounded-full ${rapido === v ? "bg-white shadow-sm" : ""}`}>{n as string}</button>)}
    </div>
  );

  // --- Otra: la persona crea su propio tipo, lo asocia a una categoria y deja todos los datos ---
  if (otra) return (
    <Pantalla titulo="Otro tipo de contacto" atras={() => setOtra(null)}>
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Lo guardo en tus contactos de confianza y le pregunto a él ahora.</p>
      <Etiqueta>¿Qué tipo es?</Etiqueta><input aria-label="Tipo" className={campo} placeholder="Ej. Abogado, Nutrióloga…" value={otra.tipo} onChange={(e) => setOtra({ ...otra, tipo: e.target.value })} />
      <Etiqueta>¿En cuál de estas va?</Etiqueta>
      <div className="flex flex-wrap gap-2">{CATEGORIAS.map((c) => <Pildora key={c.id} activa={otra.categoria === c.id} onClick={() => setOtra({ ...otra, categoria: c.id })}>{c.nombre}</Pildora>)}</div>
      <Etiqueta>Nombre</Etiqueta><input aria-label="Nombre" className={campo} value={otra.nombre} onChange={(e) => setOtra({ ...otra, nombre: e.target.value })} />
      <Etiqueta>País</Etiqueta><div className="flex gap-2"><Pildora activa={otra.pais === "MX"} onClick={() => setOtra({ ...otra, pais: "MX" })}>México +52</Pildora><Pildora activa={otra.pais === "CO"} onClick={() => setOtra({ ...otra, pais: "CO" })}>Colombia +57</Pildora></div>
      <Etiqueta>WhatsApp o teléfono</Etiqueta><input aria-label="Teléfono" inputMode="tel" className={campo} placeholder="10 dígitos" value={otra.telefono} onChange={(e) => setOtra({ ...otra, telefono: e.target.value })} />
      <Etiqueta>¿Cómo le escribo?</Etiqueta><div className="flex gap-2"><Pildora activa={otra.canal === "whatsapp"} onClick={() => setOtra({ ...otra, canal: "whatsapp" })}>WhatsApp</Pildora><Pildora activa={otra.canal === "llamada"} onClick={() => setOtra({ ...otra, canal: "llamada" })}>Llamada</Pildora></div>
      <Etiqueta>¿Con quién pides? (opcional)</Etiqueta><input aria-label="Con quién" className={campo} value={otra.con_quien} onChange={(e) => setOtra({ ...otra, con_quien: e.target.value })} />
      <Etiqueta>Notas para Porfa (opcional)</Etiqueta><textarea aria-label="Notas" rows={2} className={`${campo} h-auto py-3`} value={otra.notas} onChange={(e) => setOtra({ ...otra, notas: e.target.value })} />
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-2 pt-6">
        <button className={boton} disabled={!otra.tipo.trim() || !otra.nombre.trim() || otra.telefono.replace(/\D/g, "").length < 10 || guardarOtra.isPending} onClick={() => guardarOtra.mutate(otra)}>Guardar y seguir</button>
        <button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setOtra(null)}>Cancelar</button>
      </div>
    </Pantalla>
  );

  // --- Revisar y dar el OK ---
  if (revisar) return (
    <Pantalla titulo={`Va. ¿Le ${destino?.modo === "busca" ? "busco" : "marco"}?`} atras={() => setRevisar(false)} derecha={null}>
      <p className="-mt-2 text-[16px] text-[#4A5B73]">{destino?.modo === "busca" ? "Busco opciones cerca y te las enseño antes de contactar a nadie." : `Le pido a ${contacto?.nombre ?? destino?.nombre ?? "ese lugar"}. Si no puede, te busco otro cerca.`}</p>
      <div className={`${tarjeta} mt-4 px-4`}>
        {fila("Qué", que.trim() || subtipo || def.nombre, () => { setRevisar(false); setPaso(0); })}
        {familiar && fila("Para", familiar.nombre, () => { setRevisar(false); setPaso(0); })}
        {fila("Con", destino?.modo === "busca" ? "Que Porfa busque" : (contacto?.nombre ?? destino?.nombre ?? "Ese número"), () => { setRevisar(false); setPaso(pasos.indexOf("quien")); })}
        {fila("Cuándo", cuando, () => { setRevisar(false); setPaso(pasos.length - 1); })}
        {me.data?.home?.properties.find((p) => p.id === direccion) && fila("Desde", me.data.home.properties.find((p) => p.id === direccion)!.name, () => { setRevisar(false); setPaso(pasos.length - 1); })}
        {destino?.modo === "busca" && fila("Buscar te cuesta", "1 crédito", () => {})}
      </div>
      <p className="mt-3 text-[14px] font-semibold text-[#4A5B73]">No aparto ni se paga nada sin tu OK.</p>
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-3 pt-6">
        <button className={boton} disabled={crear.isPending} onClick={() => { setError(null); crear.mutate({ modo: "porfa" }); }}>Sí, encárgate tú</button>
        {destino?.modo !== "busca" && <button className={botonSuave} disabled={crear.isPending} onClick={() => { setError(null); crear.mutate({ modo: "yo" }); }}>Mejor yo lo mando</button>}
        <button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setRevisar(false)}>Cambiar algo</button>
      </div>
    </Pantalla>
  );

  return (
    <Pantalla titulo={rapido ? def.titulo : undefined} atras={!rapido && paso > 0 ? () => setPaso(paso - 1) : "/inicio"}>
      {interruptor}
      {!rapido && <><p className="mt-4 text-[13px] font-bold text-[#4A5B73]">Paso {paso + 1} de {pasos.length}</p>
        <div aria-hidden="true" className="mt-2 flex gap-1">{pasos.map((p, i) => <span key={p} className={`h-1.5 flex-1 rounded-sm ${i <= paso ? "bg-[#2B4BF2]" : "bg-[#C9DCFF]"}`} />)}</div></>}
      {rapido ? <>{bloqueQue}{conPara ? bloquePara : null}{bloqueQuien}{bloqueCuando}</> :
        <>{actual === "que" && <>{bloqueQue}{conPara && bloquePara}</>}{actual === "quien" && bloqueQuien}{actual === "cuando" && bloqueCuando}</>}
      <div className="mt-auto flex flex-col gap-2 pt-6">
        <Aviso texto={error} />
        <button className={boton} disabled={rapido ? !(listoQue && puede) : !puede}
          onClick={() => { if (rapido || paso === pasos.length - 1) { if (!destino) { setError("Escoge a quién le escribo."); return; } setRevisar(true); } else setPaso(paso + 1); }}>
          {rapido ? "Pedir" : paso === pasos.length - 1 ? "Revisar" : "Siguiente"}
        </button>
        {!rapido && paso > 0 && <button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => setPaso(paso - 1)}>Atrás</button>}
      </div>
    </Pantalla>
  );
}

export default function Pagina() { return <Suspense><Pedir /></Suspense>; }
