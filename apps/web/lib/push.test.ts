import test from "node:test";
import assert from "node:assert/strict";
import { esIphoneSinInstalar, esperarActivo, urlBase64ToUint8Array, type RegistroSW } from "./push.ts";

test("la llave pública se convierte a bytes", () => { assert.deepEqual([...urlBase64ToUint8Array("AQID")], [1, 2, 3]); assert.deepEqual([...urlBase64ToUint8Array("-_8")], [251, 255]); });
test("iPhone solo si no está instalada", () => {
  const ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X)";
  assert.equal(esIphoneSinInstalar(ua, false), true); assert.equal(esIphoneSinInstalar(ua, true), false); assert.equal(esIphoneSinInstalar("Mozilla/5.0 (Linux; Android 14)", false), false);
});

function trabajador(estado: string) {
  const t = new EventTarget();
  const sw = { state: estado, addEventListener: (_: "statechange", f: () => void) => t.addEventListener("statechange", f), removeEventListener: (_: "statechange", f: () => void) => t.removeEventListener("statechange", f), cambiar(nuevo: string) { sw.state = nuevo; t.dispatchEvent(new Event("statechange")); } };
  return sw;
}
test("si el service worker de avisos ya esta activo, no espera", async () => {
  await esperarActivo({ active: trabajador("activated"), installing: null, waiting: null } satisfies RegistroSW, 50);
});
test("espera a que termine de instalarse y se active", async () => {
  const sw = trabajador("installing");
  const p = esperarActivo({ active: null, installing: sw, waiting: null }, 1000);
  setTimeout(() => sw.cambiar("activated"), 10);
  await p;
});
test("si queda inutilizable o tarda de mas, falla en lugar de colgarse", async () => {
  const malo = trabajador("installing");
  const p = esperarActivo({ active: null, installing: malo, waiting: null }, 1000);
  setTimeout(() => malo.cambiar("redundant"), 10);
  await assert.rejects(p, /no activo/);
  await assert.rejects(esperarActivo({ active: null, installing: trabajador("installing"), waiting: null }, 30), /no activo/);
  await assert.rejects(esperarActivo({ active: null, installing: null, waiting: null }), /sin service worker/);
});
