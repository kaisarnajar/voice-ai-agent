import assert from "node:assert/strict";
import { test } from "node:test";
import { Schedule } from "../src/lib/schedule.ts";

test("a late piece is counted, and the voice continues after it", () => {
  const schedule = new Schedule();
  assert.equal(schedule.add(10, 1), 10.1);
  assert.equal(schedule.add(10.5, 1), 11.1);
  assert.equal(schedule.add(13, 1), 13.1);
  assert.equal(schedule.add(13.2, 1), 14.1);
  assert.equal(schedule.gaps, 1);
});

test("silence between two pieces does not count as heard", () => {
  const schedule = new Schedule();
  schedule.add(0, 1); // plays from 0.1 to 1.1
  schedule.add(6.1, 0.5); // 5 seconds late, plays from 6.2 to 6.7
  assert.equal(schedule.countHeardSeconds(10).toFixed(2), "1.50");
});

test("only the played part of a piece counts as heard", () => {
  const schedule = new Schedule();
  assert.equal(schedule.countHeardSeconds(5), 0);

  schedule.add(0, 1);
  schedule.add(0, 1);
  assert.equal(schedule.countHeardSeconds(0.05), 0);
  assert.equal(schedule.countHeardSeconds(0.5).toFixed(2), "0.40");
  assert.equal(schedule.countHeardSeconds(1.5).toFixed(2), "1.40");
});
