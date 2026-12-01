import test from "node:test";
import assert from "node:assert/strict";
import { esIphone, esSafariIphone, puedeMostrar } from "./instalar.ts";

const SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1";
const CHROME_IOS = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/123.0 Mobile/15E148 Safari/604.1";
const ANDROID = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0 Mobile Safari/537.36";

test("reconoce Safari de iPhone y no Chrome de iPhone", () => {
  assert.equal(esSafariIphone(SAFARI), true);
  assert.equal(esSafariIphone(CHROME_IOS), false);
  assert.equal(esIphone(CHROME_IOS), true);
  assert.equal(esIphone(ANDROID), false);
});
test("no insiste antes de 14 dias", () => {
  const ahora = Date.now();
  assert.equal(puedeMostrar(null, ahora), true);
  assert.equal(puedeMostrar(ahora - 3 * 86_400_000, ahora), false);
  assert.equal(puedeMostrar(ahora - 15 * 86_400_000, ahora), true);
});
