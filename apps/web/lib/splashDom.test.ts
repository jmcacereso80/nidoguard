import test from "node:test";
import assert from "node:assert/strict";
import { ocultarSplash } from "./splashDom.ts";

function escenario() {
  const el = { dataset: {} as Record<string, string | undefined>, style: {} as Record<string, string>, remove() { throw new Error("no se debe borrar"); } };
  const fondo = { disabled: false, remove() { throw new Error("no se debe borrar"); } };
  const doc = { getElementById: (id: string) => (id === "ng-splash" ? el : id === "ng-splash-fondo" ? fondo : null) };
  const tareas: (() => void)[] = [];
  return { el, fondo, doc, tareas, despues: (fn: () => void) => { tareas.push(fn); } };
}

test("oculta el splash y apaga el fondo sin borrar ningun nodo", () => {
  const { el, fondo, doc, tareas, despues } = escenario();
  ocultarSplash(doc, despues);
  assert.equal(el.style.opacity, "0");
  assert.equal(fondo.disabled, false);
  tareas.forEach((t) => t());
  assert.equal(el.style.display, "none");
  assert.equal(fondo.disabled, true);
});

test("llamarlo dos veces no repite el trabajo", () => {
  const { doc, tareas, despues } = escenario();
  ocultarSplash(doc, despues);
  ocultarSplash(doc, despues);
  assert.equal(tareas.length, 1);
});

test("sin splash en la pagina no hace nada", () => {
  assert.doesNotThrow(() => ocultarSplash({ getElementById: () => null }, () => { throw new Error("no debia programar nada"); }));
});
