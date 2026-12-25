import assert from "node:assert/strict";
import { test } from "node:test";
import { HELLO, socketUrl } from "../src/lib/protocol.ts";

test("hello describes 16 kHz mono PCM", () => {
  assert.equal(HELLO.sample_rate, 16000);
  assert.equal(HELLO.channels, 1);
  assert.equal(HELLO.encoding, "pcm16");
});

test("socket address follows the page", () => {
  const local = { protocol: "http:", hostname: "localhost" };
  const secure = { protocol: "https:", hostname: "voice.test" };
  assert.equal(socketUrl(local), "ws://localhost:8000/ws");
  assert.equal(socketUrl(secure), "wss://voice.test:8000/ws");
});
