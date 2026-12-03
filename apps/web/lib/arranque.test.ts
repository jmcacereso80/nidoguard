import test from "node:test";
import assert from "node:assert/strict";
import { CLAVE_GUARDADO, VIGENCIA_MS, debeBorrarse, guardar, leer, limpiar, type Almacen } from "./arranque.ts";

function almacen(): Almacen & { datos: Map<string, string> } {
  const datos = new Map<string, string>();
  return { datos, getItem: (k) => datos.get(k) ?? null, setItem: (k, v) => { datos.set(k, v); }, removeItem: (k) => { datos.delete(k); } };
}
const el = (llave: string, datos: unknown = { x: 1 }) => ({ llave, datos, actualizado: 1000 });

test("guarda y lee lo ultimo visto", () => {
  const a = almacen();
  guardar(a, "user_1", [el("me"), el("assets", [1, 2])], 5000);
  const g = leer(a, 6000);
  assert.equal(g?.uid, "user_1");
  assert.deepEqual(g?.elementos.map((e) => e.llave), ["me", "assets"]);
});

test("solo guarda las consultas permitidas y nada vacio", () => {
  const a = almacen();
  guardar(a, "user_1", [el("billing"), { llave: "me", datos: undefined, actualizado: 1 }], 5000);
  assert.equal(a.datos.has(CLAVE_GUARDADO), false);
  guardar(a, "", [el("me")], 5000);
  assert.equal(a.datos.has(CLAVE_GUARDADO), false);
  guardar(a, "user_1", [el("billing"), el("spaces", [])], 5000);
  assert.deepEqual(leer(a, 5001)?.elementos.map((e) => e.llave), ["spaces"]);
});

test("lo viejo o danado no se usa", () => {
  const a = almacen();
  guardar(a, "user_1", [el("me")], 1000);
  assert.equal(leer(a, 1000 + VIGENCIA_MS + 1), null);
  assert.equal(a.datos.has(CLAVE_GUARDADO), false);
  a.setItem(CLAVE_GUARDADO, "{no es json");
  assert.equal(leer(a), null);
  a.setItem(CLAVE_GUARDADO, JSON.stringify({ v: 2, uid: "u", t: 1, elementos: [] }));
  assert.equal(leer(a, 2), null);
});

test("si falla el almacenamiento la app sigue", () => {
  const roto: Almacen = { getItem: () => { throw new Error("no"); }, setItem: () => { throw new Error("lleno"); }, removeItem: () => { throw new Error("no"); } };
  assert.doesNotThrow(() => guardar(roto, "u", [el("me")]));
  assert.equal(leer(roto), null);
  assert.doesNotThrow(() => limpiar(roto));
});

test("se borra si no hay sesion o es otra persona; no antes de saberlo", () => {
  const a = almacen();
  guardar(a, "user_1", [el("me")], 1000);
  const g = leer(a, 1001);
  assert.equal(debeBorrarse(g, false, null), false);
  assert.equal(debeBorrarse(g, true, null), true);
  assert.equal(debeBorrarse(g, true, "user_2"), true);
  assert.equal(debeBorrarse(g, true, "user_1"), false);
  assert.equal(debeBorrarse(null, true, "user_1"), false);
});
