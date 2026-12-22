import test from "node:test";
import assert from "node:assert/strict";
import { CATEGORIAS, TIPOS, adivinarTipo, haceTxt, tipoDe } from "./porfa.ts";

test("los 4 encargos tienen su categoría de contactos", () => {
  assert.equal(TIPOS.length, 4);
  for (const t of TIPOS) assert.ok(CATEGORIAS.some((c) => c.id === t.categoria));
});
test("tipoDe regresa cita si no conoce el tipo", () => assert.equal(tipoDe("nada").id, "cita"));

test("adivinarTipo reconoce cada encargo y cae en cita si duda", () => {
  assert.equal(adivinarTipo("Cita con el veterinario para Luna"), "cita");
  assert.equal(adivinarTipo("Cotizar un plomero"), "servicio");
  assert.equal(adivinarTipo("Reservar una mesa para 4 el sábado"), "plan");
  assert.equal(adivinarTipo("Reclamar un cobro de mi tarjeta"), "empresa");
  assert.equal(adivinarTipo("Necesito destapar el drenaje"), "servicio");
  assert.equal(adivinarTipo("Quiero verificar en el tiffany cafe cuando es la siguiente fecha disponible para cenar"), "plan");
  assert.equal(adivinarTipo("quiero algo raro"), "cita");
});

test("haceTxt dice qué tan fresca es una respuesta", () => {
  const ahora = Date.parse("2026-12-22T03:00:00Z");
  assert.equal(haceTxt("2026-12-22T02:59:30Z", ahora), "hace un momento");
  assert.equal(haceTxt("2026-12-22T02:40:00Z", ahora), "hace 20 min");
  assert.equal(haceTxt("2026-12-22T00:00:00Z", ahora), "hace 3 h");
  assert.equal(haceTxt("2026-12-21T03:00:00Z", ahora), "hace 1 día");
  assert.equal(haceTxt("2026-12-19T03:00:00Z", ahora), "hace 3 días");
});
