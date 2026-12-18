import assert from "node:assert/strict";
import { test } from "node:test";
import { cuando, diaCorto, enlaceGoogle, enlaceOutlook } from "./calendario.ts";

const ahora = new Date(2026, 11, 18, 13, 0);  // viernes 18 dic 2026, hora local

test("cuando dice hoy, mañana, en N dias o el dia", () => {
  assert.equal(cuando(new Date(2026, 11, 18, 18, 0).toISOString(), ahora), "Hoy");
  assert.equal(cuando(new Date(2026, 11, 19, 9, 0).toISOString(), ahora), "Mañana");
  assert.equal(cuando(new Date(2026, 11, 22, 14, 0).toISOString(), ahora), "En 4 días");
  assert.match(cuando(new Date(2026, 11, 30, 14, 0).toISOString(), ahora), /30/);
});

test("diaCorto dice hoy, mañana o el día con su número", () => {
  assert.equal(diaCorto(new Date(2026, 11, 18, 18, 0).toISOString(), ahora), "Hoy");
  assert.equal(diaCorto(new Date(2026, 11, 19, 9, 0).toISOString(), ahora), "Mañana");
  assert.equal(diaCorto(new Date(2026, 11, 22, 14, 0).toISOString(), ahora), "Martes 22");
});

test("enlaces de calendario llevan titulo, fechas en UTC y lugar", () => {
  const c = { id: "x", titulo: "Cita: Deslanado", inicio: "2026-12-22T20:00:00.000Z", lugar: "Veterinaria Luna" };
  const g = new URL(enlaceGoogle(c));
  assert.equal(g.searchParams.get("text"), "Cita: Deslanado");
  assert.equal(g.searchParams.get("dates"), "20261222T200000Z/20261222T210000Z");  // sin fin: dura una hora
  assert.equal(g.searchParams.get("location"), "Veterinaria Luna");
  const o = new URL(enlaceOutlook(c));
  assert.equal(o.searchParams.get("subject"), "Cita: Deslanado");
  assert.equal(o.searchParams.get("startdt"), "2026-12-22T20:00:00.000Z");
});
