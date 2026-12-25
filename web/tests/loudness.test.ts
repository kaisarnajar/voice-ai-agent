import assert from "node:assert/strict";
import { test } from "node:test";
import { getLoudness } from "../src/lib/loudness.ts";

function makeSound(volume: number) {
  return new Float32Array(100).fill(volume);
}

test("silence is 0 and a very loud sound is 1", () => {
  assert.equal(getLoudness(makeSound(0)), 0);
  assert.equal(getLoudness(makeSound(-1)), 1);
});

test("a normal voice is clearly visible, and louder is higher", () => {
  const soft = getLoudness(makeSound(0.03));
  const normal = getLoudness(makeSound(0.1));
  assert.ok(soft > 0.2);
  assert.ok(normal > soft);
  assert.ok(normal < 0.8);
});
