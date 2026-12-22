import type { Encargo } from "./porfa.ts";

export type Grupos = { ok: Encargo[]; esto: Encargo[]; agendado: Encargo[]; listos: Encargo[] };
export type Item = { k: "ok" | "esto" | "fecha"; e: Encargo };

/** Porfa le preguntó algo al lugar y ahora necesita un dato de la persona: eso le toca a ella, como un OK. */
export const pideDato = (e: Encargo) => (e.estado === "preguntando" || e.estado === "confirmando") && !!e.dato_pendiente;

const inicioDelDia = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();

/** Reparte los encargos por lo que le toca a la persona: tu OK, lo que Porfa hace, lo agendado y lo que ya quedó esta semana. */
export function agrupar(encargos: Encargo[], ahora = new Date()): Grupos {
  const hoy = inicioDelDia(ahora);
  const haceUnaSemana = ahora.getTime() - 7 * 86400000;
  const listosTodos = encargos.filter((e) => e.estado === "listo");
  const agendado = listosTodos.filter((e) => e.inicio && new Date(e.inicio).getTime() >= hoy).sort((a, b) => new Date(a.inicio!).getTime() - new Date(b.inicio!).getTime());
  return {
    ok: encargos.filter((e) => e.estado === "respuesta" || pideDato(e)),
    esto: encargos.filter((e) => (e.estado === "preguntando" || e.estado === "confirmando") && !pideDato(e)),
    agendado,
    listos: listosTodos.filter((e) => !agendado.includes(e) && new Date(e.creado).getTime() >= haceUnaSemana),
  };
}

/** Lo que Inicio muestra: hasta 3 pendientes, uno de cada tipo si lo hay (tu OK, lo que Porfa hace, lo próximo agendado), siempre en ese orden. */
export function elegirInicio(ok: Encargo[], esto: Encargo[], agenda: Encargo[], max = 3): Item[] {
  const orden = { ok: 0, esto: 1, fecha: 2 } as const;
  const base: Item[] = [
    ...ok.slice(0, 1).map((e) => ({ k: "ok" as const, e })), ...esto.slice(0, 1).map((e) => ({ k: "esto" as const, e })), ...agenda.slice(0, 1).map((e) => ({ k: "fecha" as const, e })),
  ];
  const resto: Item[] = [...ok.slice(1).map((e) => ({ k: "ok" as const, e })), ...esto.slice(1).map((e) => ({ k: "esto" as const, e })), ...agenda.slice(1).map((e) => ({ k: "fecha" as const, e }))];
  while (base.length < max && resto.length) base.push(resto.shift()!);
  return base.slice(0, max).sort((a, b) => orden[a.k] - orden[b.k]);
}

/** Qué pasa con un encargo que Porfa está atendiendo, en una frase. */
export function textoEsto(e: Encargo): string {
  if (e.estado === "confirmando") return "Esperando que confirmen";
  return e.destino_nombre ? "Esperando que contesten" : "Buscando opciones";
}
export const poseEsto = (e: Encargo): "llamada" | "busca" => (e.estado === "confirmando" || e.destino_nombre ? "llamada" : "busca");

/** "MAR", "JUE": el día de la semana en tres letras, para el cuadrito de fecha. */
export const diaSemanaCorto = (iso: string) => new Date(iso).toLocaleDateString("es-MX", { weekday: "short" }).replace(".", "").toUpperCase();
