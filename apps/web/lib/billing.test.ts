import test from "node:test";
import assert from "node:assert/strict";
import { clampCantidad, creditos, total, ahorroAnual } from "./billing.ts";

test("la recarga va de 3 a 50", () => { assert.equal(clampCantidad(1), 3); assert.equal(clampCantidad(99), 50); assert.equal(clampCantidad(7.4), 7); });
test("singular y plural", () => { assert.equal(creditos(1), "1 crédito"); assert.equal(creditos(5), "5 créditos"); });
test("total", () => { assert.equal(total(5, 32), 160); });
test("ahorro anual", () => { assert.equal(ahorroAnual({ monthly: 32, annual: 249 } as never), 135); });

import { costoSolicitud } from "./billing.ts";
const base = { enforced: true, limits: { max_por_solicitud: 5 }, balance: { total: 2 } } as never;
test("pedir 5 con 2 créditos faltan 3 y sugiere recargar 3", () => { const c = costoSolicitud(base, 5); assert.equal(c.faltan, 3); assert.equal(c.recargaSugerida, 3); assert.equal(c.excedePlan, false); });
test("10 cotizaciones exceden el plan de 5", () => { assert.equal(costoSolicitud(base, 10).excedePlan, true); });
test("sin cobro activo no cobra", () => { assert.equal(costoSolicitud({ ...(base as object), enforced: false } as never, 5).cobra, false); });
