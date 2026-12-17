import test from "node:test";
import assert from "node:assert/strict";
import { CATEGORIAS, TIPOS, tipoDe } from "./porfa.ts";

test("los 5 encargos tienen su categoría de contactos", () => {
  assert.equal(TIPOS.length, 5);
  for (const t of TIPOS) assert.ok(CATEGORIAS.some((c) => c.id === t.categoria));
});
test("tipoDe regresa cita si no conoce el tipo", () => assert.equal(tipoDe("nada").id, "cita"));
