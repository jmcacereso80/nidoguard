import assert from "node:assert/strict";
import { test } from "node:test";
import { agrupar, diaSemanaCorto, elegirInicio, pideDato, poseEsto, textoEsto } from "./pendientes.ts";
import type { Encargo } from "./porfa.ts";

const ahora = new Date(2026, 11, 21, 15, 0);  // lunes 21 dic 2026
const mk = (id: string, estado: Encargo["estado"], extra: Partial<Encargo> = {}): Encargo => ({
  id, tipo: "cita", subtipo: null, titulo: `T${id}`, que: "", estado, modo: "busca", para: null, contacto_id: null, destino_nombre: null, destino_telefono: null,
  cuando_texto: null, vueltas: [], resultado: null, inicio: null, fin: null, creditos: 0, necesita_ok: false, creado: new Date(2026, 11, 20).toISOString(), ...extra,
});
const en = (dias: number) => new Date(2026, 11, 21 + dias, 14, 0).toISOString();

test("agrupar reparte por lo que le toca a la persona", () => {
  const g = agrupar([
    mk("1", "respuesta"), mk("2", "preguntando"), mk("3", "confirmando"), mk("4", "borrador"), mk("5", "cancelado"),
    mk("6", "listo", { inicio: en(3) }), mk("7", "listo", { inicio: en(1) }), mk("8", "listo", { inicio: en(-3), creado: new Date(2026, 11, 19).toISOString() }),
    mk("9", "listo", { creado: new Date(2026, 10, 1).toISOString() }),
  ], ahora);
  assert.deepEqual(g.ok.map((e) => e.id), ["1"]);
  assert.deepEqual(g.esto.map((e) => e.id), ["2", "3"]);
  assert.deepEqual(g.agendado.map((e) => e.id), ["7", "6"]);   // por fecha, lo más próximo primero
  assert.deepEqual(g.listos.map((e) => e.id), ["8"]);          // lo viejo no entra
});

test("una cita de hoy más temprano todavía cuenta como agendada", () => {
  const g = agrupar([mk("1", "listo", { inicio: new Date(2026, 11, 21, 9, 0).toISOString() })], ahora);
  assert.equal(g.agendado.length, 1);
});

test("elegirInicio muestra uno de cada tipo y en orden", () => {
  const i = elegirInicio([mk("o1", "respuesta"), mk("o2", "respuesta")], [mk("e1", "preguntando")], [mk("a1", "listo", { inicio: en(1) })]);
  assert.deepEqual(i.map((x) => `${x.k}:${x.e.id}`), ["ok:o1", "esto:e1", "fecha:a1"]);
});

test("elegirInicio rellena hasta 3 y no se pasa", () => {
  const e = [mk("e1", "preguntando"), mk("e2", "preguntando"), mk("e3", "preguntando"), mk("e4", "preguntando")];
  assert.deepEqual(elegirInicio([], e, []).map((x) => x.e.id), ["e1", "e2", "e3"]);
  assert.deepEqual(elegirInicio([], [], []), []);
  const dos = elegirInicio([], [mk("e1", "preguntando")], [mk("a1", "listo", { inicio: en(1) }), mk("a2", "listo", { inicio: en(2) })]);
  assert.deepEqual(dos.map((x) => x.e.id), ["e1", "a1", "a2"]);
});

test("textoEsto y poseEsto dicen qué pasa con lo que Porfa atiende", () => {
  assert.equal(textoEsto(mk("1", "preguntando")), "Buscando opciones");
  assert.equal(textoEsto(mk("1", "preguntando", { destino_nombre: "Plomería Ruiz" })), "Esperando que contesten");
  assert.equal(textoEsto(mk("1", "confirmando")), "Esperando que confirmen");
  assert.equal(poseEsto(mk("1", "preguntando")), "busca");
  assert.equal(poseEsto(mk("1", "preguntando", { destino_nombre: "X" })), "llamada");
  assert.equal(poseEsto(mk("1", "confirmando")), "llamada");
});

test("diaSemanaCorto da tres letras en mayúsculas", () => {
  assert.equal(diaSemanaCorto(new Date(2026, 11, 22, 14, 0).toISOString()), "MAR");
  assert.equal(diaSemanaCorto(new Date(2026, 11, 24, 14, 0).toISOString()), "JUE");
});

test("si Porfa necesita un dato de la persona, el pendiente le toca a ella (durazno)", () => {
  const conDato = mk("d1", "preguntando", { dato_pendiente: "¿Qué días te acomodan?" });
  const espera = mk("w1", "preguntando");
  assert.ok(pideDato(conDato) && !pideDato(espera) && !pideDato(mk("r1", "respuesta")));
  const g = agrupar([conDato, espera]);
  assert.deepEqual(g.ok.map((e) => e.id), ["d1"]);
  assert.deepEqual(g.esto.map((e) => e.id), ["w1"]);
});
