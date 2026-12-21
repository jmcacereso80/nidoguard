"use client";
import { useEffect, useRef, useState } from "react";
import { useUser } from "@clerk/nextjs";
import { Icon } from "@/components/Icon";

// Recorrido de bienvenida: se muestra solo la primera vez que alguien entra a Inicio y se puede volver a ver desde Mi cuenta.
const PASOS = [
  { icono: "sparkle", titulo: "Bienvenido a Porfa", texto: "Tú le dices qué necesitas y Porfa se encarga: le escribe por WhatsApp o le llama al lugar por ti. Te lo mostramos en menos de un minuto." },
  { icono: "list", titulo: "Cuatro cosas que le puedes encargar", texto: "Una cita, resolver algo con una empresa, un servicio en casa o un plan. Solo escríbelo en “¿Qué necesitas?”, en Inicio, y Porfa entiende de cuál se trata." },
  { icono: "user", titulo: "Tus contactos de confianza", texto: "Guarda a tu dentista, tu plomero o tu restaurante favorito en Mi cuenta (tu inicial, arriba a la derecha), en “Contactos de confianza”. Al pedir algo, Porfa les escribe primero a ellos. Si no tienes, te busca opciones." },
  { icono: "check", titulo: "Tú das el OK", texto: "Porfa pregunta precio y horarios y te los muestra en “Necesita tu OK”. Tú escoges. No aparta ni se paga nada sin tu OK." },
  { icono: "calendar", titulo: "Tus pendientes y tu calendario", texto: "Lo que Porfa está haciendo y lo que ya quedó agendado está en Inicio y en Pendientes. En Calendario lo ves por lista, semana o mes. Te recordamos un día y una hora antes." },
  { icono: "heart", titulo: "Pide para los tuyos", texto: "En Mi cuenta toca “Mi familia y mis mascotas” (el corazón) y agrégalos. Al pedir una cita o un servicio, escoge “¿Para quién es?”." },
] as const;

const clave = (id: string) => `porfa_tutorial_${id}`;
function leer(k: string) { try { return localStorage.getItem(k); } catch { return null; } }
function guardar(k: string) { try { localStorage.setItem(k, "1"); } catch { /* sin almacenamiento: se vuelve a mostrar */ } }

export function Tutorial() {
  const { user, isLoaded } = useUser();
  const [abierto, setAbierto] = useState(false);
  const [i, setI] = useState(0);
  const sig = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!isLoaded || !user) return;
    const forzado = new URLSearchParams(window.location.search).get("tutorial") === "1";
    if (forzado || !(leer(clave(user.id)) || leer(`ng_tutorial_${user.id}`))) { setI(0); setAbierto(true); }
  }, [isLoaded, user]);

  const cerrar = () => { if (user) guardar(clave(user.id)); setAbierto(false); if (new URLSearchParams(window.location.search).has("tutorial")) window.history.replaceState(null, "", window.location.pathname); };

  useEffect(() => {
    if (!abierto) return;
    sig.current?.focus();
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") cerrar(); };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto, i]);

  if (!abierto) return null;
  const p = PASOS[i];
  const ultimo = i === PASOS.length - 1;
  return (
    <div className="fixed inset-0 z-[60] flex items-end justify-center bg-[rgba(16,43,64,.5)] p-3 sm:items-center">
      <div role="dialog" aria-modal="true" aria-labelledby="tut-titulo" className="w-full max-w-md rounded-[32px] bg-[#FBFCFE] p-6 shadow-2xl">
        <div className="flex items-center justify-between">
          <p className="text-[13px] font-bold text-muted">{i + 1} de {PASOS.length}</p>
          <button type="button" onClick={cerrar} className="min-h-11 px-2 text-[14px] font-extrabold text-navy">Saltar</button>
        </div>
        <div className="mt-2 flex flex-col items-center text-center">
          <span aria-hidden className="grid h-24 w-24 place-items-center rounded-full bg-white/80 text-navy shadow-[0_10px_26px_rgba(18,38,63,.16)]"><Icon name={p.icono} size={44} stroke={1.8} /></span>
          <h2 id="tut-titulo" className="mt-5 text-[24px] font-extrabold leading-tight tracking-tight">{p.titulo}</h2>
          <p className="mt-2 min-h-[96px] text-[15px] leading-snug text-muted">{p.texto}</p>
        </div>
        <div className="mt-3 flex justify-center gap-1.5" aria-hidden>
          {PASOS.map((_, n) => <span key={n} className={`h-2 rounded-full transition-all ${n === i ? "w-6 bg-navy" : "w-2 bg-navy/25"}`} />)}
        </div>
        <div className="mt-5 flex gap-2.5">
          {i > 0 && <button type="button" className="btn btn-ghost flex-1" onClick={() => setI(i - 1)}>Atrás</button>}
          <button ref={sig} type="button" className="btn flex-[2]" onClick={() => (ultimo ? cerrar() : setI(i + 1))}>{ultimo ? "Empezar" : "Siguiente"}</button>
        </div>
      </div>
    </div>
  );
}
