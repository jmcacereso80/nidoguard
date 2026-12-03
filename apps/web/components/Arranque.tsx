"use client";
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth } from "@clerk/nextjs";
import { LLAVES_GUARDADAS, debeBorrarse, esLlaveGuardada, guardar, leer, limpiar, type Guardado } from "@/lib/arranque";

/** Apaga la pantalla de arranque (ver SplashArranque). Se toca el DOM directo: el elemento viene del servidor. */
function quitarSplash() {
  const el = document.getElementById("ng-splash");
  if (!el || el.dataset.saliendo) return;
  el.dataset.saliendo = "1";
  el.style.opacity = "0";
  // La franja de la barra de estado estaba azul por el fondo de <html>; se devuelve al fondo normal junto con el splash.
  window.setTimeout(() => { el.remove(); document.getElementById("ng-splash-fondo")?.remove(); }, 260);
}

/**
 * Abre la app al instante: recupera lo ultimo que se vio (inicio, equipos, espacios) mientras Clerk y la API
 * terminan de cargar, y lo vuelve a guardar cada vez que llegan datos nuevos. Si no hay sesion, o es de otra
 * persona, lo guardado se borra y nunca se muestra.
 */
export function Arranque() {
  const qc = useQueryClient();
  const { isLoaded, userId } = useAuth();
  const [restaurado, setRestaurado] = useState(false);
  const guardadoInicial = useRef<Guardado | null>(null);
  const uid = useRef<string | null>(null);
  uid.current = userId ?? null;

  // 1) Al abrir: devolver al cache lo guardado (despues de hidratar, para no chocar con el HTML del servidor).
  useEffect(() => {
    const g = leer(window.localStorage);
    guardadoInicial.current = g;
    g?.elementos.forEach((e) => qc.setQueryData([e.llave], e.datos, { updatedAt: e.actualizado }));
    setRestaurado(true);
  }, [qc]);

  // 2) Con la sesion conocida: si no corresponde, borrar.
  useEffect(() => {
    if (!isLoaded) return;
    // Sin sesion (incluye cerrar sesion) siempre se borra; con sesion, solo si lo guardado era de otra persona.
    if (!userId || debeBorrarse(guardadoInicial.current, true, userId)) {
      LLAVES_GUARDADAS.forEach((k) => qc.removeQueries({ queryKey: [k] }));
      limpiar(window.localStorage);
      guardadoInicial.current = null;
    }
  }, [isLoaded, userId, qc]);

  // 3) Guardar cada vez que llegan datos nuevos (con una pausa corta para no escribir de mas).
  useEffect(() => {
    let temporizador: ReturnType<typeof setTimeout> | undefined;
    const escribir = () => {
      const id = uid.current;
      if (!id) return;
      const elementos = LLAVES_GUARDADAS.flatMap((llave) => {
        const q = qc.getQueryCache().find({ queryKey: [llave], exact: true });
        return q?.state.data !== undefined && q.state.status === "success"
          ? [{ llave, datos: q.state.data, actualizado: q.state.dataUpdatedAt }] : [];
      });
      guardar(window.localStorage, id, elementos);
    };
    const baja = qc.getQueryCache().subscribe((ev) => {
      if (ev.type !== "updated" || ev.action.type !== "success" || !esLlaveGuardada(ev.query.queryKey[0])) return;
      clearTimeout(temporizador);
      temporizador = setTimeout(escribir, 400);
    });
    return () => { baja(); clearTimeout(temporizador); };
  }, [qc]);

  // 4) Quitar la pantalla de arranque: en cuanto hay algo que mostrar (lo guardado) o Clerk ya sabe quien eres.
  const hayGuardado = restaurado && qc.getQueryData(["me"]) !== undefined;
  useEffect(() => { if (hayGuardado || isLoaded) quitarSplash(); }, [hayGuardado, isLoaded]);
  useEffect(() => { const t = window.setTimeout(quitarSplash, 6000); return () => window.clearTimeout(t); }, []);

  return null;
}
