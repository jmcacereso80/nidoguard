import test from "node:test";
import assert from "node:assert/strict";
import { clampCantidad, costoEncargo, creditos, total, ahorroAnual } from "./billing.ts";

test("la recarga va de 3 a 50", () => { assert.equal(clampCantidad(1), 3); assert.equal(clampCantidad(99), 50); assert.equal(clampCantidad(7.4), 7); });
test("singular y plural", () => { assert.equal(creditos(1), "1 crédito"); assert.equal(creditos(5), "5 créditos"); });
test("medios créditos", () => { assert.equal(creditos(0.5), "medio crédito"); assert.equal(creditos(1.5), "1.5 créditos"); assert.equal(creditos(2.5), "2.5 créditos"); });
test("cuánto cuesta un encargo según el canal", () => { assert.equal(costoEncargo("whatsapp"), 0.5); assert.equal(costoEncargo("llamada"), 1); assert.equal(costoEncargo(null), 0.5); });
test("total", () => { assert.equal(total(5, 32), 160); });
test("Free cobra por grupo: 1 $35, 2 $69, 3 $98, 5 $167", () => { const b = { "3": 98, "2": 69 }; assert.deepEqual([1, 2, 3, 5, 6].map((n) => total(n, 35, b)), [35, 69, 98, 167, 196]); });
test("ahorro anual", () => { assert.equal(ahorroAnual({ monthly: 32, annual: 249 } as never), 135); });

import { costoServicio, costoSolicitud } from "./billing.ts";
const base = { enforced: true, balance: { total: 2 } } as never;
test("cuesta 1, 2 o 3 créditos según las cotizaciones", () => { assert.deepEqual([1, 3, 5].map(costoServicio), [1, 2, 3]); });
test("pedir hasta 5 con 2 créditos falta 1 y sugiere recargar el mínimo", () => { const c = costoSolicitud(base, 5); assert.equal(c.creditos, 3); assert.equal(c.faltan, 1); assert.equal(c.recargaSugerida, 3); });
test("pedir hasta 3 con 2 créditos alcanza", () => { assert.equal(costoSolicitud(base, 3).faltan, 0); });
test("sin cobro activo no cobra", () => { assert.equal(costoSolicitud({ ...(base as object), enforced: false } as never, 3).cobra, false); });
