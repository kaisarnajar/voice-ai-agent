// The messages we exchange with the voice server.

import type { Marks } from "./turns.ts";

export const SAMPLES_PER_SECOND = 16000; // the server expects this rate

/** 20 ms of microphone sound, as 16-bit whole numbers. */
export type AudioFrame = Int16Array<ArrayBuffer>;

/** Our first message: it tells the server which audio format we use. */
export const HELLO = {
  type: "hello",
  version: 5,
  encoding: "pcm16",
  sample_rate: SAMPLES_PER_SECOND,
  channels: 1,
};

/** Our messages that are only a name. */
export type ClientMessage =
  | "start" // the user starts to talk
  | "end_of_speech" // the user has finished talking
  | "playback_done"; // the user has heard the whole answer

/** Every message the server can send us. */
export type ServerMessage =
  | { type: "ready"; version: number }
  | { type: "pong"; t: number }
  | { type: "stats"; frames: number; bytes: number }
  | { type: "live_text"; sure: string; guess: string } // while the user talks
  | { type: "question"; text: string } // what the user said
  | { type: "sentence"; text: string } // the next sentence of the answer
  | { type: "audio_start"; sample_rate: number; marks: Marks }
  | { type: "turn_done" }
  | { type: "turn_failed"; message: string }
  | { type: "error"; message: string };

/** The voice server runs on port 8000 of the same computer as the page. */
export function getServerUrl(pageProtocol: string, pageHost: string) {
  // A secure page may only open a secure connection.
  if (pageProtocol === "https:") {
    return `wss://${pageHost}:8000/ws`;
  }
  return `ws://${pageHost}:8000/ws`;
}
