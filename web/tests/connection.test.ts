import assert from "node:assert/strict";
import { test } from "node:test";
import { describe } from "../src/lib/connection.ts";

test("only a lost or refused connection can be retried", () => {
  assert.equal(describe({ status: "connecting" }).canRetry, false);
  assert.equal(describe({ status: "connected" }).canRetry, false);
  assert.equal(describe({ status: "offline" }).canRetry, true);
  assert.equal(describe({ status: "refused", reason: "x" }).canRetry, true);
});

test("a refusal shows the server's reason", () => {
  const { text } = describe({ status: "refused", reason: "wrong version" });
  assert.match(text, /wrong version/);
});
