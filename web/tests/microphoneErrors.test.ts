import assert from "node:assert/strict";
import { test } from "node:test";
import { explainMicrophoneError } from "../src/lib/microphoneErrors.ts";

test("each microphone problem has its own message", () => {
  assert.equal(explainMicrophoneError("NotFoundError").title, "No microphone.");
  assert.equal(explainMicrophoneError("NotAllowedError").title, "Mic is blocked.");
  assert.equal(explainMicrophoneError("NotReadableError").title, "Mic is busy.");
  assert.equal(explainMicrophoneError("MicrophoneLost").title, "Microphone lost.");
});

test("an unknown problem still gets a message", () => {
  assert.equal(explainMicrophoneError("OtherError").title, "Mic didn’t start.");
});
