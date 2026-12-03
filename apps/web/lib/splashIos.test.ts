import test from "node:test";
import assert from "node:assert/strict";
import { existsSync } from "node:fs";
import { imagenesDeArranque } from "./splashIos.ts";

test("cada imagen de arranque existe y tiene su regla de pantalla", () => {
  const lista = imagenesDeArranque();
  assert.equal(lista.length, 10);
  for (const { url, media } of lista) {
    assert.ok(existsSync(new URL(`../public${url}`, import.meta.url)), `falta ${url}`);
    assert.match(media, /device-width: \d+px\) and \(device-height: \d+px\) and \(-webkit-device-pixel-ratio: [23]\) and \(orientation: portrait\)/);
  }
  const iphone14 = lista.find((i) => i.url.endsWith("1170x2532.png"));
  assert.ok(iphone14?.media.includes("390px") && iphone14.media.includes("844px"));
});
