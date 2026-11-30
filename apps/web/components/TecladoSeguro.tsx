"use client";

import { useEffect, useState } from "react";

/**
 * En el celular el teclado y las barras del navegador tapan el campo que se esta
 * escribiendo. Al tocar un campo dejamos espacio abajo y lo subimos a la parte alta.
 */
export function TecladoSeguro() {
  const [abierto, setAbierto] = useState(false);

  useEffect(() => {
    let cierre: ReturnType<typeof setTimeout> | undefined;
    let subida: ReturnType<typeof setTimeout> | undefined;

    const esCampo = (el: EventTarget | null): el is HTMLElement =>
      el instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName);

    const alEntrar = (e: FocusEvent) => {
      if (!esCampo(e.target)) return;
      const campo = e.target;
      clearTimeout(cierre);
      setAbierto(true);
      clearTimeout(subida);
      // Esperamos a que el teclado termine de subir antes de mover la pantalla.
      subida = setTimeout(() => campo.scrollIntoView({ block: "start", behavior: "smooth" }), 350);
    };
    const alSalir = () => {
      clearTimeout(cierre);
      cierre = setTimeout(() => setAbierto(false), 200);
    };

    document.addEventListener("focusin", alEntrar);
    document.addEventListener("focusout", alSalir);
    return () => {
      document.removeEventListener("focusin", alEntrar);
      document.removeEventListener("focusout", alSalir);
      clearTimeout(cierre);
      clearTimeout(subida);
    };
  }, []);

  return <div aria-hidden style={{ height: abierto ? "60dvh" : 0 }} />;
}
