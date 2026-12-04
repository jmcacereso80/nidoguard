import test from "node:test";
import assert from "node:assert/strict";
import { queAtienden, telefonoBonito, type Tecnico } from "./trustedUtil.ts";
import { quoteTrust } from "./servicios.ts";

const t = (id: string, asset_ids: string[]): Tecnico => ({ id, name: id, phone: "5512345678", is_whatsapp: true, asset_ids });

test("el teléfono se muestra con espacios", () => {
  assert.equal(telefonoBonito("5512345678"), "55 1234 5678");
  assert.equal(telefonoBonito("+525512345678"), "55 1234 5678");
});

test("solo salen los técnicos que atienden ese equipo (sin equipos marcados = todos)", () => {
  const lista = [t("todos", []), t("aire", ["a1"]), t("lavadora", ["a2"])];
  assert.deepEqual(queAtienden(lista, "a1").map((x) => x.id), ["todos", "aire"]);
  assert.deepEqual(queAtienden(lista, null).map((x) => x.id), ["todos"]);
});

test("la cotización de un técnico de confianza lo dice y no pide verificación", () => {
  assert.equal(quoteTrust({ verified: false, first_time: true, trusted: true })?.text, "Tu técnico de confianza");
  assert.equal(quoteTrust({ verified: false, first_time: true })?.text, "Primera vez en NidoGuard");
});
