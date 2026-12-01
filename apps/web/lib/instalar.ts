// Ayudas para ofrecer la instalacion de la app (pantalla de inicio del telefono).
export type EstadoInstalar = "instalada" | "android" | "iphone" | "otro";

export function esIphone(ua: string, maxTouch = 0): boolean {
  return /iPhone|iPad|iPod/.test(ua) || (/Macintosh/.test(ua) && maxTouch > 1);
}

/** Safari de iPhone es el unico que puede agregar a la pantalla de inicio; Chrome/Firefox/apps dentro de otras apps no. */
export function esSafariIphone(ua: string, maxTouch = 0): boolean {
  return esIphone(ua, maxTouch) && /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS|OPiOS|GSA|Instagram|FBAN|FBAV|Line/.test(ua);
}

const DIAS_SIN_INSISTIR = 14;
export function puedeMostrar(descartadaEn: number | null, ahora = Date.now()): boolean {
  return descartadaEn === null || ahora - descartadaEn > DIAS_SIN_INSISTIR * 86_400_000;
}
