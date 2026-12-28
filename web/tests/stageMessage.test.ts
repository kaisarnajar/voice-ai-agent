import assert from "node:assert/strict";
import { test } from "node:test";
import { chooseMessage } from "../src/lib/stageMessage.ts";

const ENDED = {
  status: "connected",
  microphoneState: "off",
  microphoneError: "",
  isMuted: false,
  turnState: "listening",
  activity: "",
  turnError: "",
  endReason: "silence",
} as const;

test("after the goodbye the page says how to go on", () => {
  const { title, text } = chooseMessage(ENDED);

  assert.equal(title, "Goodbye for now.");
  assert.equal(text, "It was quiet for a while. Press Start to go on.");
});

test("each reason has its own words, and never its internal name", () => {
  function getText(endReason: string) {
    return chooseMessage({ ...ENDED, endReason }).text;
  }

  assert.match(getText("max_duration"), /time limit/);
  const neutral = "The call has ended. Press Start to go on.";
  assert.equal(getText("abusive"), neutral);
  assert.equal(getText("something_new"), neutral);
});

test("a new start or a lost connection replaces the goodbye", () => {
  const starting = { ...ENDED, endReason: null, microphoneState: "starting" } as const;
  assert.equal(chooseMessage(starting).title, "May I listen?");
  const offline = chooseMessage({ ...ENDED, status: "offline" });
  assert.equal(offline.title, "No connection.");
});

test("a refused call gets a clear reason", () => {
  const busy = chooseMessage({ ...ENDED, endReason: "too_many_calls" });
  assert.equal(busy.title, "Not right now.");
  assert.match(busy.text, /Press Start again/);
  const spent = chooseMessage({ ...ENDED, endReason: "spending_limit" });
  assert.match(spent.text, /limit for today/);
});

test("a muted user learns how to go on", () => {
  const muted = { ...ENDED, endReason: null, microphoneState: "on", isMuted: true } as const;
  assert.match(chooseMessage(muted).text, /Press Unmute/);
  const speaking = chooseMessage({ ...muted, turnState: "speaking" });
  assert.doesNotMatch(speaking.text, /start talking/);
});

test("the page says what a tool is doing", () => {
  const working = { ...ENDED, endReason: null, activity: "Searching the web…" } as const;
  for (const turnState of ["thinking", "speaking"] as const) {
    assert.equal(chooseMessage({ ...working, turnState }).text, "Searching the web…");
  }
});
