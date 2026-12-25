import assert from "node:assert/strict";
import { test } from "node:test";
import { calculateSpeed, formatRoundTrip } from "../src/lib/stats.ts";

test("speed is the difference between two totals", () => {
  const previous = { frames: 100, bytes: 64000 };
  const current = { frames: 150, bytes: 96000 };

  assert.deepEqual(calculateSpeed(previous, current), {
    framesPerSecond: 50,
    bytesPerSecond: 32000,
  });
});

test("speed is zero when no sound arrives", () => {
  const totals = { frames: 100, bytes: 64000 };

  assert.deepEqual(calculateSpeed(totals, totals), {
    framesPerSecond: 0,
    bytesPerSecond: 0,
  });
});

test("the round trip is easy to read", () => {
  assert.equal(formatRoundTrip(null), "–");
  assert.equal(formatRoundTrip(0.4), "< 1 ms");
  assert.equal(formatRoundTrip(23.7), "24 ms");
});
