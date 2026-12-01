import test from "node:test";
import assert from "node:assert/strict";
import { clampCantidad, creditos, total, ahorroAnual } from "./billing.ts";

test("la recarga va de 3 a 50", () => { assert.equal(clampCantidad(1), 3); assert.equal(clampCantidad(99), 50); assert.equal(clampCantidad(7.4), 7); });
test("singular y plural", () => { assert.equal(creditos(1), "1 crédito"); assert.equal(creditos(5), "5 créditos"); });
test("total", () => { assert.equal(total(5, 32), 160); });
test("ahorro anual", () => { assert.equal(ahorroAnual({ monthly: 32, annual: 249 } as never), 135); });
