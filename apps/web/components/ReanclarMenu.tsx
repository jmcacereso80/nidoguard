"use client";
import { useEffect } from "react";

/** iPhone: tras abrir el teclado, otra app (Calendario) o volver a la pestaña, Safari a veces deja los elementos fijos a media pantalla
 *  hasta que se mueve la página. Un `scrollTo` al mismo lugar los vuelve a anclar al borde de abajo. */
export function ReanclarMenu() {
  useEffect(() => {
    const anclar = () => window.requestAnimationFrame(() => window.scrollTo(window.scrollX, window.scrollY));
    const vv = window.visualViewport;
    vv?.addEventListener("resize", anclar);
    window.addEventListener("pageshow", anclar);
    window.addEventListener("orientationchange", anclar);
    document.addEventListener("focusout", anclar);
    document.addEventListener("visibilitychange", anclar);
    return () => {
      vv?.removeEventListener("resize", anclar);
      window.removeEventListener("pageshow", anclar);
      window.removeEventListener("orientationchange", anclar);
      document.removeEventListener("focusout", anclar);
      document.removeEventListener("visibilitychange", anclar);
    };
  }, []);
  return null;
}
