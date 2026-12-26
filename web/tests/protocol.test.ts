import assert from "node:assert/strict";
import { test } from "node:test";
import { getServerUrl, HELLO } from "../src/lib/protocol.ts";

test("hello describes the audio format the server accepts", () => {
  assert.equal(HELLO.version, 10);
  assert.equal(HELLO.encoding, "pcm16");
  assert.equal(HELLO.sample_rate, 16000);
  assert.equal(HELLO.channels, 1);
});

test("a normal page uses ws", () => {
  assert.equal(getServerUrl("http:", "localhost"), "ws://localhost:8000/ws");
});

test("a secure page uses wss", () => {
  assert.equal(getServerUrl("https:", "voice.test"), "wss://voice.test:8000/ws");
});
