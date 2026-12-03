import test from "node:test";
import assert from "node:assert/strict";
import { clampCantidad, creditos, total, ahorroAnual } from "./billing.ts";

test("la recarga va de 3 a 50", () => { assert.equal(clampCantidad(1), 3); assert.equal(clampCantidad(99), 50); assert.equal(clampCantidad(7.4), 7); });
test("singular y plural", () => { assert.equal(creditos(1), "1 crédito"); assert.equal(creditos(5), "5 créditos"); });
test("total", () => { assert.equal(total(5, 32), 160); });
test("ahorro anual", () => { assert.equal(ahorroAnual({ monthly: 32, annual: 249 } as never), 135); });

import { costoServicio, costoSolicitud } from "./billing.ts";
const base = { enforced: true, balance: { total: 2 } } as never;
test("cuesta 1, 2 o 3 créditos según las cotizaciones", () => { assert.deepEqual([1, 3, 10].map(costoServicio), [1, 2, 3]); });
test("pedir hasta 10 con 2 créditos falta 1 y sugiere recargar el mínimo", () => { const c = costoSolicitud(base, 10); assert.equal(c.creditos, 3); assert.equal(c.faltan, 1); assert.equal(c.recargaSugerida, 3); });
test("pedir hasta 3 con 2 créditos alcanza", () => { assert.equal(costoSolicitud(base, 3).faltan, 0); });
test("sin cobro activo no cobra", () => { assert.equal(costoSolicitud({ ...(base as object), enforced: false } as never, 3).cobra, false); });
