// Funciones puras de técnicos de confianza (sin React) para poder probarlas.
export type Tecnico = { id: string; name: string; phone: string; is_whatsapp: boolean; asset_ids: string[] };

/** "5512345678" -> "55 1234 5678". */
export function telefonoBonito(t: string): string {
  const d = t.replace(/\D/g, "").slice(-10);
  return d.length === 10 ? `${d.slice(0, 2)} ${d.slice(2, 6)} ${d.slice(6)}` : t;
}

/** Los técnicos que atienden este equipo (sin equipos marcados = todos). Sin equipo en la solicitud: todos. */
export function queAtienden(lista: Tecnico[], assetId: string | null): Tecnico[] {
  return lista.filter((t) => t.asset_ids.length === 0 || (assetId != null && t.asset_ids.includes(assetId)));
}

export const TEXTO_CONFIANZA = "A tus técnicos de confianza no les pedimos verificar su identidad. Si no contestan WhatsApp, los llamamos, y para confirmar la visita les pedimos su WhatsApp.";
