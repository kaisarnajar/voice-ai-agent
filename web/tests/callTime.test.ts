import assert from "node:assert/strict";
import { test } from "node:test";
import { formatCallTime } from "../src/lib/callTime.ts";

test("the call time has minutes and two digits of seconds", () => {
  assert.equal(formatCallTime(0), "0:00");
  assert.equal(formatCallTime(65), "1:05");
  assert.equal(formatCallTime(750), "12:30");
});
