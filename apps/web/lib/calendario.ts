/** Enlaces para agregar una cita al calendario de la persona: Google y Outlook se abren en su cuenta; el de iPhone baja un .ics. */
export type CitaCal = { id: string; titulo: string; inicio: string; fin?: string | null; lugar?: string | null };

const fin = (c: CitaCal) => (c.fin ? new Date(c.fin) : new Date(new Date(c.inicio).getTime() + 60 * 60 * 1000));
const basico = (d: Date) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");  // 20261222T200000Z
const detalles = "Agendado por Porfa.";

export function enlaceGoogle(c: CitaCal): string {
  const q = new URLSearchParams({ action: "TEMPLATE", text: c.titulo, dates: `${basico(new Date(c.inicio))}/${basico(fin(c))}`, details: detalles, location: c.lugar ?? "" });
  return `https://calendar.google.com/calendar/render?${q}`;
}

export function enlaceOutlook(c: CitaCal): string {
  const q = new URLSearchParams({ path: "/calendar/action/compose", rru: "addevent", subject: c.titulo, startdt: new Date(c.inicio).toISOString(), enddt: fin(c).toISOString(), body: detalles, location: c.lugar ?? "" });
  return `https://outlook.live.com/calendar/0/deeplink/compose?${q}`;
}

export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** "Hoy", "Mañana", "En 3 días" o el día, para decir cuándo es lo más próximo. */
export function cuando(inicio: string, ahora = new Date()): string {
  const d = new Date(inicio);
  const dias = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() - new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate()).getTime()) / 86400000);
  if (dias <= 0) return "Hoy";
  if (dias === 1) return "Mañana";
  if (dias < 7) return `En ${dias} días`;
  return cap(d.toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "short" }));
}


/** "Hoy", "Mañana" o "Martes 22": el día corto de una cita, para las tarjetas. */
export function diaCorto(inicio: string, ahora = new Date()): string {
  const d = new Date(inicio);
  const dias = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() - new Date(ahora.getFullYear(), ahora.getMonth(), ahora.getDate()).getTime()) / 86400000);
  if (dias === 0) return "Hoy";
  if (dias === 1) return "Mañana";
  return `${cap(d.toLocaleDateString("es-MX", { weekday: "long" }))} ${d.getDate()}`;
}
