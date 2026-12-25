import assert from "node:assert/strict";
import { test } from "node:test";
import { FrameBuilder, toWholeNumber } from "../public/pcm.js";

test("decimals become whole numbers", () => {
  assert.equal(toWholeNumber(0), 0);
  assert.equal(toWholeNumber(0.5), 16384);
  assert.equal(toWholeNumber(-0.5), -16384);
});

test("sound that is too loud is cut at the limit", () => {
  assert.equal(toWholeNumber(1.5), 32767);
  assert.equal(toWholeNumber(-1.5), -32768);
});

test("a frame is returned only when it is full", () => {
  const builder = new FrameBuilder();

  const early = builder.add(new Float32Array(319));
  assert.equal(early.length, 0);

  const full = builder.add(new Float32Array(1));
  assert.equal(full.length, 1);
  assert.equal(full[0].byteLength, 640);
});

test("samples that do not fit go into the next frame", () => {
  const builder = new FrameBuilder();
  const silence = new Float32Array(300);
  const loud = new Float32Array(340).fill(0.5);

  builder.add(silence);
  const [first, second] = builder.add(loud);

  assert.equal(first[299], 0); // the last silent sample
  assert.equal(first[300], 16384); // the first loud sample
  assert.equal(second[0], 16384);
  assert.equal(second[319], 16384);
});
