// Datos de la ultima sesion guardados en el telefono para pintar la app al instante al abrirla.
// Se vuelven a pedir al servidor en cuanto la sesion esta lista; esto solo evita la pantalla vacia.

export const CLAVE_GUARDADO = "ng:arranque:v1";
export const LLAVES_GUARDADAS = ["me", "hoy", "contactos", "familia", "prefs", "assets", "spaces"] as const;
export const VIGENCIA_MS = 30 * 24 * 60 * 60 * 1000;

export type Elemento = { llave: string; datos: unknown; actualizado: number };
export type Guardado = { v: 1; uid: string; t: number; elementos: Elemento[] };
export type Almacen = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export function esLlaveGuardada(llave: unknown): llave is (typeof LLAVES_GUARDADAS)[number] {
  return typeof llave === "string" && (LLAVES_GUARDADAS as readonly string[]).includes(llave);
}

export function guardar(almacen: Almacen, uid: string, elementos: Elemento[], ahora = Date.now()): void {
  const utiles = elementos.filter((e) => esLlaveGuardada(e.llave) && e.datos !== undefined);
  try {
    if (!uid || utiles.length === 0) return;
    const g: Guardado = { v: 1, uid, t: ahora, elementos: utiles };
    almacen.setItem(CLAVE_GUARDADO, JSON.stringify(g));
  } catch { /* sin espacio o modo privado: la app funciona igual, solo abre mas lento */ }
}

export function leer(almacen: Almacen, ahora = Date.now()): Guardado | null {
  try {
    const crudo = almacen.getItem(CLAVE_GUARDADO);
    if (!crudo) return null;
    const g = JSON.parse(crudo) as Guardado;
    if (g?.v !== 1 || typeof g.uid !== "string" || !Array.isArray(g.elementos)) return null;
    if (typeof g.t !== "number" || ahora - g.t > VIGENCIA_MS) { limpiar(almacen); return null; }
    const elementos = g.elementos.filter((e) => esLlaveGuardada(e?.llave) && typeof e.actualizado === "number");
    return { ...g, elementos };
  } catch {
    return null;
  }
}

export function limpiar(almacen: Almacen): void {
  try { almacen.removeItem(CLAVE_GUARDADO); } catch { /* nada que hacer */ }
}

/** Con la sesion ya conocida: si no hay sesion, o es de otra persona, lo guardado no se debe mostrar. */
export function debeBorrarse(guardado: Guardado | null, sesionLista: boolean, userId: string | null | undefined): boolean {
  if (!guardado || !sesionLista) return false;
  return !userId || guardado.uid !== userId;
}
