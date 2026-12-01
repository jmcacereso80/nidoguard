import test from "node:test";
import assert from "node:assert/strict";
import { esIphoneSinInstalar, urlBase64ToUint8Array } from "./push.ts";

test("la llave pública se convierte a bytes", () => { assert.deepEqual([...urlBase64ToUint8Array("AQID")], [1, 2, 3]); assert.deepEqual([...urlBase64ToUint8Array("-_8")], [251, 255]); });
test("iPhone solo si no está instalada", () => {
  const ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X)";
  assert.equal(esIphoneSinInstalar(ua, false), true); assert.equal(esIphoneSinInstalar(ua, true), false); assert.equal(esIphoneSinInstalar("Mozilla/5.0 (Linux; Android 14)", false), false);
});
