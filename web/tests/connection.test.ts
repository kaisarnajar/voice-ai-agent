import assert from "node:assert/strict";
import { test } from "node:test";
import { STATUS_INFO } from "../src/lib/connection.ts";

test("we can retry only when the connection failed", () => {
  assert.equal(STATUS_INFO.connecting.canRetry, false);
  assert.equal(STATUS_INFO.connected.canRetry, false);
  assert.equal(STATUS_INFO.offline.canRetry, true);
  assert.equal(STATUS_INFO.refused.canRetry, true);
});
