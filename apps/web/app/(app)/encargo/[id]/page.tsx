"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Icon } from "@/components/Icon";
import { Pulpo } from "@/components/porfa/Pulpo";
import { Error as Aviso, Pantalla, boton, botonSuave, campo, tarjeta } from "@/components/porfa/ui";
import { ApiError, Me, useApi } from "@/lib/api";
import { DatosReservaHoja } from "@/components/porfa/DatosReservaHoja";
import { faltaParaReservar } from "@/lib/micasa";
import { CalendarioHoja } from "@/components/porfa/Calendario";
import { Encargo, RESPUESTA_VIEJA_MIN, ResumenListo, diaLargo, haceTxt, hora } from "@/lib/porfa";

const SIGUIENTE: { id: string; t: string; d: string }[] = [
  { id: "apartar", t: "Apartar con estos datos", d: "Vuelvo a contactarlos para confirmar lo que me dijeron." },
  { id: "preguntar", t: "Preguntar algo más", d: "Me dices qué quieres saber y se lo pregunto." },
  { id: "comparar", t: "Comparar con otro lugar", d: "Busco otro lugar cerca y lo comparamos." },
  { id: "guardar", t: "Guardarlo", d: "Lo dejo anotado por si luego lo quieres." },
];

/** Textos de la pantalla "Listo" según el caso: es la misma pantalla para cita, servicio, plan y empresa. */
const LISTO: Record<string, { titulo: string; precio: string; atiende: string; llevar: string }> = {
  cita: { titulo: "Listo, quedó agendado", precio: "Te va a costar", atiende: "Te atiende", llevar: "Debes llevar" },
  servicio: { titulo: "Listo, quedó la visita", precio: "Costo", atiende: "Va a ir", llevar: "Ten listo" },
  plan: { titulo: "Listo, quedó tu reservación", precio: "Costo o consumo mínimo", atiende: "Te atiende", llevar: "Debes llevar" },
  empresa: { titulo: "Listo, ya lo aclaré", precio: "Costo", atiende: "Te atendió", llevar: "Ten a la mano" },
};

/** Lo que la persona necesita saber cuando ya quedó: costo, qué llevar, anticipo, duración, garantía, solución y plazo, según el caso. */
function ResumenCita({ r }: { r: ResumenListo }) {
  const t = LISTO[r.tipo] ?? LISTO.cita;
  const filas: [string, string][] = [];
  if (r.solucion) filas.push(["Solución propuesta", r.solucion]);
  if (r.plazo) filas.push(["En cuánto tiempo", r.plazo]);
  if (r.precio) filas.push([t.precio, r.precio]);
  if (r.anticipo) filas.push(["Anticipo", r.anticipo]);
  if (r.duracion) filas.push(["Dura", r.duracion]);
  if (r.garantia) filas.push(["Garantía", r.garantia]);
  if (r.atiende) filas.push([t.atiende, r.atiende]);
  if (r.incluye.length) filas.push(["Incluye", r.incluye.join(", ")]);
  if (r.condiciones) filas.push(["Ten en cuenta", r.condiciones]);
  if (!filas.length && !r.llevar.length) return null;
  return (
    <section aria-label="Resumen" className="mt-4 rounded-[26px] bg-[#E6EEFF] p-4">
      <h2 className="text-[17px] font-bold">Resumen</h2>
      {r.llevar.length > 0 && (
        <div className="mt-2">
          <p className="text-[13px] font-bold text-[#3D4E66]">{t.llevar}</p>
          <ul className="mt-1 flex flex-col gap-1">{r.llevar.map((x) => <li key={x} className="flex gap-2 text-[16px] font-semibold leading-snug"><span aria-hidden="true">✓</span>{x}</li>)}</ul>
        </div>
      )}
      <dl className="mt-3 flex flex-col gap-2">
        {filas.map(([k, v]) => <div key={k}><dt className="text-[13px] font-bold text-[#3D4E66]">{k}</dt><dd className="text-[16px] font-semibold leading-snug">{v}</dd></div>)}
      </dl>
    </section>
  );
}

export default function EncargoPantalla() {
  const { id } = useParams<{ id: string }>();
  const api = useApi();
  const qc = useQueryClient();
  const [nota, setNota] = useState("");
  const [preguntando, setPreguntando] = useState(false);
  const [contestaron, setContestaron] = useState("");
  const [dato, setDato] = useState("");
  const [calendarioAbierto, setCalendarioAbierto] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const q = useQuery({ queryKey: ["encargo", id], queryFn: () => api<Encargo>(`/encargos/${id}`, { quiet: true }), refetchInterval: (s) => (["preguntando", "confirmando"].includes(s.state.data?.estado ?? "") ? 8000 : false) });
  const e = q.data;
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/me") });
  const faltaReservar = me.data ? faltaParaReservar(me.data) : [];
  const [hojaDatos, setHojaDatos] = useState<"cerrada" | "abierta" | "apartar">("cerrada");
  const msg = useQuery({ queryKey: ["mensaje", id], queryFn: () => api<{ texto: string; enlace: string }>(`/encargos/${id}/mensaje`), enabled: e?.modo === "yo" });
  const refrescar = () => { qc.invalidateQueries({ queryKey: ["encargo", id] }); qc.invalidateQueries({ queryKey: ["hoy"] }); };
  const fallo = (x: unknown) => setError(x instanceof ApiError ? x.message : "Algo salió mal. Inténtalo de nuevo.");
  const siguiente = useMutation({ mutationFn: (accion: string) => api(`/encargos/${id}/siguiente`, { method: "POST", body: JSON.stringify({ accion, nota: (accion === "apartar" ? (horario || propuesta.trim()) : nota.trim()) || null }) }), onSuccess: refrescar, onError: fallo });
  const cancelar = useMutation({ mutationFn: () => api(`/encargos/${id}/cancelar`, { method: "POST" }), onSuccess: refrescar, onError: fallo });
  const [horario, setHorario] = useState<string | null>(null);
  const [propuesta, setPropuesta] = useState("");
  const elegir = useMutation({ mutationFn: (indice: number) => api(`/encargos/${id}/elegir`, { method: "POST", body: JSON.stringify({ indice }) }), onSuccess: refrescar, onError: fallo });
  const enLinea = useMutation({ mutationFn: (indice: number) => api<{ url: string }>(`/encargos/${id}/en-linea`, { method: "POST", body: JSON.stringify({ indice }) }), onSuccess: refrescar, onError: fallo });
  const guardar = useMutation({ mutationFn: () => api(`/encargos/${id}/guardar-contacto`, { method: "POST" }), onSuccess: () => { refrescar(); qc.invalidateQueries({ queryKey: ["contactos"] }); }, onError: fallo });
  const [noGuardar, setNoGuardar] = useState(false);
  useEffect(() => { try { setNoGuardar(localStorage.getItem(`ng:guardar-no:${id}`) === "1"); } catch { /* sin almacenamiento */ } }, [id]);
  const darDato = useMutation({ mutationFn: () => api(`/encargos/${id}/dato`, { method: "POST", body: JSON.stringify({ texto: dato.trim() }) }), onSuccess: () => { setDato(""); refrescar(); }, onError: fallo });
  const ya = useMutation({ mutationFn: () => api(`/encargos/${id}/ya-contestaron`, { method: "POST", body: JSON.stringify({ texto: contestaron }) }), onSuccess: refrescar, onError: fallo });

  const hojaEl = hojaDatos !== "cerrada" && faltaReservar.length > 0 ? (
    <DatosReservaHoja me={me.data} onCerrar={() => setHojaDatos("cerrada")} onGuardado={() => { const seguir = hojaDatos === "apartar"; setHojaDatos("cerrada"); if (seguir) siguiente.mutate("apartar"); }} />
  ) : null;
  if (!e) return <Pantalla atras="/inicio"><p>Cargando…</p></Pantalla>;
  const v = e.vueltas.at(-1);
  const sinDatos = !!(v?.incompleta || v?.sin_respuesta);
  const telefonoCard = e.telefono_compartido ? (
    <section role="status" className={`${tarjeta} mt-4 p-4`}>
      <p className="text-[16px] font-bold leading-snug">Le di tu número a {e.destino_nombre || "el lugar"}</p>
      <p className="mt-1 text-[14px] text-[#4A5B73]">Lo pidieron para mandarte la información. Desde aquí la reservación es tuya: cualquier cambio lo ves directo con ellos, por tu celular.</p>
    </section>
  ) : null;
  const guardarCard = e.guardable && !noGuardar && e.destino_nombre ? (
    <section className={`${tarjeta} mt-4 p-4`}>
      <p className="text-[16px] font-bold leading-snug">¿Guardo a {e.destino_nombre} en tus contactos?</p>
      <p className="mt-1 text-[14px] text-[#4A5B73]">Así la próxima vez le pides directo, sin buscar.</p>
      <div className="mt-3 flex gap-2">
        <button className="h-11 flex-1 rounded-full bg-[#2B4BF2] text-[15px] font-bold text-white" disabled={guardar.isPending} onClick={() => guardar.mutate()}>Sí, guárdalo</button>
        <button className="h-11 flex-1 rounded-full bg-[#E8EEF8] text-[15px] font-bold text-[#12263F]" onClick={() => { setNoGuardar(true); try { localStorage.setItem(`ng:guardar-no:${id}`, "1"); } catch { /* sin almacenamiento */ } }}>No, gracias</button>
      </div>
    </section>
  ) : null;

  if (e.estado === "listo") return (
    <Pantalla atras="/inicio">
      <div className="flex flex-col items-center pt-6 text-center">
        <Pulpo pose="listo" alto={132} alt="Porfa celebra" />
        <h1 className="mt-4 text-[34px] font-bold leading-[1.1]">{e.resultado?.en_linea ? "Te dejé el enlace para reservar" : e.resultado?.guardado ? "Listo, lo guardé" : (LISTO[e.tipo] ?? LISTO.cita).titulo}</h1>
      </div>
      <div className={`${tarjeta} mt-6 p-4`}>
        <p className="text-[20px] font-bold leading-tight">{e.resultado?.titulo ?? e.titulo}</p>
        {e.inicio && <p className="mt-2 text-[16px] font-semibold">{diaLargo(e.inicio)} · {hora(e.inicio)}</p>}
        {(e.resultado?.lugar ?? e.destino_nombre) && <p className="mt-1 text-[15px] text-[#4A5B73]">{e.resultado?.lugar ?? e.destino_nombre}</p>}
        {(e.resumen_listo?.folio ?? e.resultado?.folio) && <p className="mt-1 text-[14px] font-semibold text-[#4A5B73]">Folio {e.resumen_listo?.folio ?? e.resultado?.folio}</p>}
        {e.para && <p className="mt-1 text-[13px] text-[#4A5B73]">Para {e.para}</p>}
      </div>
      {e.resumen_listo && <ResumenCita r={e.resumen_listo} />}
      {e.resultado?.en_linea && <a href={e.resultado.en_linea} target="_blank" rel="noopener noreferrer" className={`${boton} mt-4`}>Abrir la página para reservar</a>}
      {telefonoCard}{guardarCard}
      {e.inicio && <p className="mt-3 text-[14px] text-[#4A5B73]">Te lo recuerdo aquí en la app un día y una hora antes.</p>}
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-3 pt-6">
        {e.inicio && <button className={boton} onClick={() => setCalendarioAbierto(true)}><Icon name="calendar" size={20} />Agregar a mi calendario</button>}
        <Link href="/inicio" className={botonSuave}>Volver al inicio</Link>
      </div>
      {calendarioAbierto && e.inicio && <CalendarioHoja cita={{ id: e.id, titulo: e.resultado?.titulo ?? e.titulo, inicio: e.inicio, fin: e.fin, lugar: e.resultado?.lugar }} onClose={() => setCalendarioAbierto(false)} />}
    </Pantalla>
  );

  if (e.estado === "respuesta" && v) return (
    <Pantalla titulo={e.titulo} atras="/inicio">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">{v.no_confirmada ? "La cita no quedó confirmada" : e.destino_nombre ? `Esto me dijo ${e.destino_nombre}` : "Esto me contestaron"}</p>
      <section className="mt-4 rounded-[26px] bg-[#FFD3C2] p-4">
        <p className="text-[17px] font-bold leading-snug">{v.resumen}</p>
        {v.de === "negocio" && v.at && <p className="mt-1 text-[13px] font-semibold text-[#12263F]/70">Respondieron {haceTxt(v.at)}</p>}
        {v.de === "negocio" && v.at && Date.now() - new Date(v.at).getTime() > RESPUESTA_VIEJA_MIN * 60000 && <p className="mt-2 rounded-2xl bg-white/70 px-3 py-2 text-[13.5px] font-semibold">Esta respuesta ya tiene rato: puede que el lugar o el horario ya no estén disponibles. Si apartas, Porfa lo confirma primero con el negocio.</p>}
        {v.precio && <p className="mt-2 text-[28px] font-bold">{v.precio}</p>}
        {!!v.incluye.length && <ul className="mt-2 list-disc pl-5 text-[15px]">{v.incluye.map((x) => <li key={x}>{x}</li>)}</ul>}
        {!!v.horarios.length && <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Escoge un horario">{v.horarios.map((h) => <button key={h} type="button" aria-pressed={horario === h} onClick={() => setHorario(horario === h ? null : h)} className={`rounded-full px-3 py-2 text-[14px] font-bold ${horario === h ? "bg-[#2B4BF2] text-white" : "bg-white"}`}>{h}</button>)}</div>}
        {!!v.opciones?.length && <ul className="mt-3 flex flex-col gap-2">{v.opciones.map((o, i) => <li key={o.telefono} className="rounded-2xl bg-white p-3"><p className="text-[16px] font-bold">{o.nombre}{o.calificacion ? ` · ${o.calificacion}★` : ""}</p><p className="text-[13px] text-[#4A5B73]">{o.direccion}</p>{o.canal && <p className="text-[12.5px] font-semibold text-[#4A5B73]">{o.canal === "llamada" ? "Teléfono normal: Porfa le llama" : "Tiene WhatsApp: Porfa le escribe"}</p>}{o.reservar_url ? (
          <div className="mt-2 flex flex-col gap-2">
            <button disabled={enLinea.isPending} onClick={() => { window.open(o.reservar_url, "_blank", "noopener"); enLinea.mutate(i); }} className="h-10 rounded-full bg-[#2B4BF2] px-4 text-[14px] font-bold text-white">Reservar yo en línea</button>
            <p className="-mt-1 text-[12.5px] text-[#4A5B73]">Se abre la página de reservación; ahí escoges fecha y hora. No se te cobra más.</p>
            <button disabled={elegir.isPending} onClick={() => elegir.mutate(i)} className="h-10 rounded-full bg-[#E8EEF8] px-4 text-[14px] font-bold text-[#12263F]">{o.canal === "llamada" ? "Que Porfa le llame" : "Que Porfa le escriba"}</button>
          </div>
        ) : <button disabled={elegir.isPending} onClick={() => elegir.mutate(i)} className="mt-2 h-10 rounded-full bg-[#2B4BF2] px-4 text-[14px] font-bold text-white">Preguntarle a este</button>}</li>)}</ul>}
        {v.condiciones && <p className="mt-3 text-[14px]">{v.condiciones}</p>}
      </section>
      {telefonoCard}{guardarCard}
      {v.transcripcion && <details className={`${tarjeta} mt-3 px-4 py-3`}><summary className="cursor-pointer text-[15px] font-bold">Ver lo que dijeron completo</summary><p className="mt-2 whitespace-pre-wrap text-[14px] text-[#4A5B73]">{v.transcripcion}</p></details>}
      {sinDatos && (
        <section className="mt-6">
          {e.negocio_dijo && <p className="mb-3 rounded-2xl bg-white px-4 py-3 text-[15px] shadow-sm"><span className="block text-[12.5px] font-bold text-[#4A5B73]">{e.destino_nombre ?? "El lugar"} te escribió:</span>“{e.negocio_dijo}”</p>}
          <h2 className="mb-2 text-[22px] font-bold">¿Qué día y hora le propongo?</h2>
          <textarea aria-label="Día y hora que propones" className={`${campo} h-auto py-3`} rows={2} placeholder="Por ejemplo: mañana a las 9 pm, o el jueves después de las 8" value={propuesta} onChange={(x) => setPropuesta(x.target.value)} />
          <div className="mt-3 flex flex-col gap-2">
            <button className={boton} disabled={siguiente.isPending || propuesta.trim().length < 3} onClick={() => (faltaReservar.length > 0 && (e.tipo === "plan" || e.tipo === "cita") ? setHojaDatos("apartar") : siguiente.mutate("apartar"))}>Proponérselo a {e.destino_nombre ?? "este lugar"}</button>
            <button className={botonSuave} disabled={siguiente.isPending} onClick={() => siguiente.mutate("comparar")}>Buscar otro lugar</button>
            <button className="flex min-h-11 w-full items-center justify-center text-[14px] font-extrabold text-[#4A5B73]" disabled={cancelar.isPending} onClick={() => cancelar.mutate()}>Ya no lo quiero</button>
          </div>
        </section>
      )}
      {!v.opciones?.length && !sinDatos && <>
      <h2 className="mb-2 mt-6 text-[22px] font-bold">¿Qué hacemos?</h2>
      {faltaReservar.length > 0 && (e.tipo === "plan" || e.tipo === "cita") && <p className="mb-2 rounded-2xl bg-[#FFE9DF] px-3 py-2 text-[14px] font-semibold">Para apartar, completa {faltaReservar.join(" y ")}. <button type="button" className="underline" onClick={() => setHojaDatos("abierta")}>Completar mis datos</button></p>}
      {e.tipo === "plan" && <p className="mb-2 text-[13px] text-[#4A5B73]">Si el lugar pide un teléfono para mandarte la información, Porfa le da el tuyo. Después, la reservación la manejas tú desde tu celular.</p>}
      {!!v.horarios.length && !horario && <p className="mb-2 text-[13px] text-[#4A5B73]">Si vas a apartar, escoge arriba el horario.</p>}
      <div className="flex flex-col gap-2">
        {SIGUIENTE.map((s) => (
          <button key={s.id} disabled={siguiente.isPending} onClick={() => (s.id === "apartar" && faltaReservar.length > 0 && (e.tipo === "plan" || e.tipo === "cita") ? setHojaDatos("apartar") : s.id === "preguntar" && !preguntando ? setPreguntando(true) : siguiente.mutate(s.id))} className={`${tarjeta} px-4 py-3 text-left`}>
            <span className="block text-[16px] font-bold">{s.t}</span><span className="block text-[13px] text-[#4A5B73]">{s.d}</span>
          </button>
        ))}
      </div>
      </>}
      {preguntando && !v.opciones?.length && !sinDatos && <textarea aria-label="Qué quieres preguntar" className={`${campo} mt-3 h-auto py-3`} rows={2} placeholder="¿Qué quieres que les pregunte?" value={nota} onChange={(x) => setNota(x.target.value)} />}
      <Aviso texto={error} />
      {hojaEl}
    </Pantalla>
  );

  if (e.estado === "borrador" && e.modo === "yo") return (
    <Pantalla titulo="Mándalo tú" atras="/inicio">
      <p className="-mt-2 text-[15px] text-[#4A5B73]">Ya te dejé el mensaje listo.</p>
      <div className="mt-4 rounded-[22px] bg-[#E6EEFF] p-4 text-[16px] leading-snug">{msg.data?.texto ?? "…"}</div>
      <a href={msg.data?.enlace} target="_blank" rel="noreferrer" className={`${boton} mt-4`}>Abrir WhatsApp</a>
      <h2 className="mb-2 mt-7 text-[20px] font-bold">Ya me contestaron</h2>
      <textarea aria-label="Lo que contestaron" className={`${campo} h-auto py-3`} rows={3} placeholder="Pega o escribe lo que te dijeron" value={contestaron} onChange={(x) => setContestaron(x.target.value)} />
      <Aviso texto={error} />
      <button className={`${botonSuave} mt-3`} disabled={!contestaron.trim() || ya.isPending} onClick={() => ya.mutate()}>Ya me contestaron</button>
    </Pantalla>
  );

  if (e.estado === "cancelado") return (
    <Pantalla titulo="Lo cancelé" atras="/inicio"><p className="text-[16px] text-[#4A5B73]">{e.titulo}</p><Link href="/inicio" className={`${botonSuave} mt-auto`}>Volver al inicio</Link></Pantalla>
  );

  return (
    <Pantalla atras="/inicio">
      <div className="flex flex-col items-center pt-8 text-center">
        <Pulpo pose="llamada" alto={132} alt="Porfa está en eso" />
        <h1 className="mt-4 text-[32px] font-bold leading-[1.1]">Va, estoy en eso</h1>
        <p className="mt-2 text-[16px] text-[#4A5B73]">{e.estado === "confirmando" ? `Ya le pedí a ${e.destino_nombre ?? "el negocio"} que aparte lo que escogiste. Falta que lo confirme.` : e.destino_nombre ? `${e.canal_destino === "llamada" ? "Le llamé" : "Le escribí"} a ${e.destino_nombre}. Falta que conteste.` : "Estoy buscando opciones cerca."}</p>
      </div>
      <div className={`${tarjeta} mt-8 p-4`}><p className="text-[18px] font-bold">{e.titulo}</p>{e.cuando_texto && <p className="mt-1 text-[14px] text-[#4A5B73]">{e.cuando_texto}</p>}{e.detalles && <p className="mt-1 whitespace-pre-line text-[13px] text-[#4A5B73]">{e.detalles}</p>}{e.para && <p className="text-[14px] text-[#4A5B73]">Para {e.para}</p>}</div>
      {telefonoCard}{guardarCard}
      {e.aviso_intento && (
        <section role="status" className="mt-4 rounded-[26px] bg-[#FFD3C2] p-4">
          <p className="text-[18px] font-bold leading-tight">No pude hablar con el lugar</p>
          <p className="mt-1 text-[15px] text-[#12263F]/90">{e.aviso_intento}</p>
          <button className="mt-3 h-11 w-full rounded-full bg-white text-[15px] font-bold text-[#12263F]" disabled={cancelar.isPending} onClick={() => cancelar.mutate()}>Cancelar encargo</button>
        </section>
      )}
      {e.dato_pendiente && (
        <section className="mt-4 rounded-[26px] bg-[#FFD3C2] p-4">
          <p className="text-[13px] font-bold uppercase tracking-wide text-[#12263F]/70">Necesito un dato tuyo</p>
          <p className="mt-1 text-[18px] font-bold leading-tight">{e.dato_pendiente}</p>
          <p className="mt-1 text-[14px] text-[#12263F]/80">El negocio lo preguntó y yo no lo tengo. Mientras tanto sigo con lo demás.</p>
          <textarea aria-label="Tu respuesta" className={`${campo} mt-3 h-auto py-3`} rows={2} placeholder="Escribe tu respuesta" value={dato} onChange={(x) => setDato(x.target.value)} />
          <button className={`${boton} mt-3`} disabled={!dato.trim() || darDato.isPending} onClick={() => darDato.mutate()}>Contestar</button>
        </section>
      )}
      {e.estado === "confirmando" && (
        <ul className="mt-4 flex flex-col gap-2 text-[15px]">
          <li>✓ Le pregunté a {e.destino_nombre ?? "el negocio"}</li>
          <li>✓ Tú escogiste: <b>{e.vueltas.at(-1)?.siguiente?.nota ?? "el horario"}</b></li>
          <li className="font-bold">… Esperando que confirmen. Te aviso cuando contesten.</li>
        </ul>
      )}
      <p className="mt-4 text-center text-[15px] font-semibold">Puedes salir de la app: cuando conteste, te aviso aquí con una ventanita.</p>
      <Aviso texto={error} />
      <div className="mt-auto flex flex-col gap-2 pt-6">
        <Link href="/inicio" className={boton}>Volver al inicio</Link>
        <button className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={() => cancelar.mutate()}>Cancelar encargo</button>
      </div>
    </Pantalla>
  );
}
