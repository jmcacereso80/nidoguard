// Oculta la pantalla de arranque SIN sacarla del DOM: React la tiene registrada en su arbol, y si se borra a mano
// la siguiente navegacion falla con "removeChild/insertBefore" y la pagina se rompe ("This page couldn't load").

type Nodo = { dataset: Record<string, string | undefined>; style: Record<string, string> };
type Hoja = { disabled: boolean };
export type Documento = { getElementById(id: string): unknown };

export function ocultarSplash(doc: Documento, despues: (fn: () => void, ms: number) => unknown): void {
  const el = doc.getElementById("ng-splash") as Nodo | null;
  if (!el || el.dataset.saliendo) return;
  el.dataset.saliendo = "1";
  el.style.opacity = "0";
  despues(() => {
    el.style.display = "none";
    el.style.pointerEvents = "none";
    // La franja de la barra de estado estaba azul por el fondo de <html>: se apaga la hoja, no se borra.
    const fondo = doc.getElementById("ng-splash-fondo") as unknown as Hoja | null;
    if (fondo) fondo.disabled = true;
  }, 260);
}
