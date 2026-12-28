import assert from "node:assert/strict";
import { test } from "node:test";
import { chooseMessage } from "../src/lib/stageMessage.ts";

const ENDED = {
  status: "connected",
  microphoneState: "off",
  microphoneError: "",
  turnState: "listening",
  turnError: "",
  hasEnded: true,
} as const;

test("after the goodbye the page says how to go on", () => {
  const { title, text } = chooseMessage(ENDED);

  assert.equal(title, "Goodbye for now.");
  assert.match(text, /Press Start/);
});

test("a new start or a lost connection replaces the goodbye", () => {
  const starting = { ...ENDED, hasEnded: false, microphoneState: "starting" } as const;
  assert.equal(chooseMessage(starting).title, "May I listen?");
  const offline = chooseMessage({ ...ENDED, status: "offline" });
  assert.equal(offline.title, "No connection.");
});
