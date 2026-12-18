"use client";
import { useAuth } from "@clerk/nextjs";
import { useQuery } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { boton, botonSuave } from "@/components/porfa/ui";
import { CalendarioHoja } from "@/components/porfa/Calendario";
import { useApi } from "@/lib/api";
import { diaLargo, hora } from "@/lib/porfa";

type Aviso = { id: string; tipo: string; titulo: string; estado: string; vueltas: number; destino_nombre: string | null; dato_pendiente: string | null; no_confirmada: boolean; resumen: string; inicio: string | null; lugar: string | null; guardado?: boolean };
type Popup = { clave: string; id: string; titulo: string; texto: string; ver: string; tipo: "respuesta" | "dato" | "listo" | "recordatorio" | "no_confirmada"; aviso: Aviso };
const VISTOS = "porfa:avisos:vistos";
const HORA = 3600_000;

function leerVistos(): string[] | null { try { const s = localStorage.getItem(VISTOS); return s ? JSON.parse(s) : null; } catch { return null; } }
function guardarVistos(v: string[]) { try { localStorage.setItem(VISTOS, JSON.stringify(v.slice(-300))); } catch {} }

/** Eventos de un aviso que merecen una ventanita. La clave identifica el evento: cada uno se muestra una sola vez. */
function eventos(a: Aviso, ahora: number, prefs?: { recordar_dia_antes: boolean; recordar_hora_antes: boolean }): Popup[] {
  const quien = a.destino_nombre ?? "El negocio";
  const out: Popup[] = [];
  if (a.dato_pendiente) out.push({ clave: `dato:${a.id}:${a.dato_pendiente}`, id: a.id, titulo: "Necesito un dato tuyo", texto: a.dato_pendiente, ver: "Contestar", tipo: "dato", aviso: a });
  else if (a.estado === "respuesta" && a.no_confirmada) out.push({ clave: `nc:${a.id}:${a.vueltas}`, id: a.id, titulo: "No quedó confirmada", texto: a.resumen.replace(/^No quedó confirmada\.\s*/, "") || `${quien} no pudo confirmar.`, ver: "Ver qué sigue", tipo: "no_confirmada", aviso: a });
  else if (a.estado === "respuesta") out.push({ clave: `resp:${a.id}:${a.vueltas}`, id: a.id, titulo: `${quien} ya contestó`, texto: a.resumen || "Entra para ver qué me dijeron.", ver: "Ver respuesta", tipo: "respuesta", aviso: a });
  else if (a.estado === "listo" && !a.inicio && !a.guardado) {  // por ejemplo un asunto con una empresa: no hay fecha ni calendario, pero sí un resultado
    out.push({ clave: `listo:${a.id}`, id: a.id, titulo: "¡Listo, ya lo aclaré!", texto: a.resumen || a.titulo, ver: "Ver resumen", tipo: "recordatorio", aviso: a });
  } else if (a.estado === "listo" && a.inicio) {
    const titulo = a.tipo === "servicio" ? "¡Listo, quedó la visita!" : a.tipo === "plan" ? "¡Listo, quedó tu reservación!" : "¡Listo, quedó agendado!";
    out.push({ clave: `listo:${a.id}`, id: a.id, titulo, texto: `${a.titulo}. ${diaLargo(a.inicio)} a las ${hora(a.inicio)}.`, ver: "Ver resumen", tipo: "listo", aviso: a });
    const falta = new Date(a.inicio).getTime() - ahora;
    if (falta > 0 && falta <= HORA && prefs?.recordar_hora_antes) out.push({ clave: `rec-hora:${a.id}`, id: a.id, titulo: "Tu cita es en una hora", texto: `${a.titulo}, a las ${hora(a.inicio)}.`, ver: "Ver", tipo: "recordatorio", aviso: a });
    else if (falta > HORA && falta <= 24 * HORA && prefs?.recordar_dia_antes) out.push({ clave: `rec-dia:${a.id}`, id: a.id, titulo: "Tienes una cita pronto", texto: `${a.titulo}. ${diaLargo(a.inicio)} a las ${hora(a.inicio)}.`, ver: "Ver", tipo: "recordatorio", aviso: a });
  }
  return out;
}

/** Ventanitas dentro de la app cuando Porfa tiene algo que decirte: te contestaron, falta un dato, quedó agendado o no se confirmó. */
export function Avisos() {
  const { isSignedIn } = useAuth();
  const api = useApi();
  const router = useRouter();
  const ruta = usePathname() ?? "";
  const activo = !!isSignedIn && !ruta.startsWith("/sign-") && !ruta.startsWith("/landing");
  const avisos = useQuery({ queryKey: ["avisos"], queryFn: () => api<Aviso[]>("/encargos/avisos", { quiet: true }), enabled: activo, refetchInterval: 10_000, retry: false });
  const prefs = useQuery({ queryKey: ["prefs"], queryFn: () => api<{ recordar_dia_antes: boolean; recordar_hora_antes: boolean }>("/preferencias", { quiet: true }), enabled: activo, retry: false });
  const [cola, setCola] = useState<Popup[]>([]);
  const [calendario, setCalendario] = useState<Aviso | null>(null);

  useEffect(() => {
    if (!avisos.data) return;
    const ahora = Date.now();
    const todos = avisos.data.flatMap((a) => eventos(a, ahora, prefs.data));
    const vistos = leerVistos();
    if (vistos === null) { guardarVistos(todos.map((p) => p.clave)); return; }  // primera vez: lo que ya habia no se avisa
    const nuevos = todos.filter((p) => !vistos.includes(p.clave));
    if (!nuevos.length) return;
    guardarVistos([...vistos, ...nuevos.map((p) => p.clave)]);
    const aqui = nuevos.filter((p) => ruta.startsWith(`/encargo/${p.id}`) && p.tipo !== "listo");  // ya esta viendo ese encargo: la pantalla ya lo dice
    const mostrar = nuevos.filter((p) => !aqui.includes(p));
    if (mostrar.length) setCola((c) => [...c, ...mostrar]);
  }, [avisos.data, prefs.data, ruta]);

  const actual = cola[0];
  const cerrar = () => setCola((c) => c.slice(1));
  if (calendario?.inicio) return <CalendarioHoja cita={{ id: calendario.id, titulo: calendario.titulo, inicio: calendario.inicio, lugar: calendario.lugar }} onClose={() => { setCalendario(null); cerrar(); }} />;
  if (!actual || !activo) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end bg-[#12263F]/40" role="dialog" aria-modal="true" aria-label={actual.titulo}>
      <div className="mx-auto w-full max-w-md rounded-t-[28px] bg-[#FBFCFE] px-5 pb-8 pt-6 text-[#12263F]">
        <h2 className="text-[26px] font-bold leading-[1.1]">{actual.titulo}</h2>
        <p className="mt-2 text-[16px] leading-snug text-[#4A5B73]">{actual.texto}</p>
        <div className="mt-5 flex flex-col gap-2.5">
          {actual.tipo === "listo" && <button type="button" className={boton} onClick={() => setCalendario(actual.aviso)}>Agregar a mi calendario</button>}
          <button type="button" className={actual.tipo === "listo" ? botonSuave : boton} onClick={() => { cerrar(); router.push(`/encargo/${actual.id}`); }}>{actual.ver}</button>
          <button type="button" className="h-11 text-[15px] font-bold text-[#4A5B73]" onClick={cerrar}>{actual.tipo === "listo" ? "Ahorita no" : "Después"}</button>
        </div>
      </div>
    </div>
  );
}
