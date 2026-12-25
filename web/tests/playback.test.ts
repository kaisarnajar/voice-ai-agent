import assert from "node:assert/strict";
import { test } from "node:test";
import { toDecimals } from "../src/lib/playback.ts";

test("whole numbers become decimals between -1 and 1", () => {
  const sound = new Int16Array([0, 16384, -16384, -32768]).buffer;

  assert.deepEqual([...toDecimals(sound)], [0, 0.5, -0.5, -1]);
});

test("the loudest sample stays below 1", () => {
  const [loudest] = toDecimals(new Int16Array([32767]).buffer);

  assert.ok(loudest > 0.999 && loudest < 1);
});
