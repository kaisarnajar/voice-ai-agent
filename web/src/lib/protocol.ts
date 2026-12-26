import type { Marks } from "./turns.ts";

export const SAMPLES_PER_SECOND = 16000;

export type AudioFrame = Int16Array<ArrayBuffer>;

export const HELLO = {
  type: "hello",
  version: 8,
  encoding: "pcm16",
  sample_rate: SAMPLES_PER_SECOND,
  channels: 1,
};

export type ClientMessage = "start" | "playback_done" | "stop";

export type TurnState = "listening" | "user_speaking" | "thinking" | "speaking";

export type ServerMessage =
  | { type: "ready"; version: number }
  | { type: "pong"; t: number }
  | { type: "stats"; frames: number; bytes: number }
  | { type: "state"; state: TurnState }
  | { type: "live_text"; sure: string; guess: string }
  | { type: "question"; text: string }
  | { type: "sentence"; text: string }
  | { type: "audio_start"; sample_rate: number; marks: Marks }
  | { type: "turn_done" }
  | { type: "turn_failed"; message: string }
  | { type: "error"; message: string };

export function getServerUrl(pageProtocol: string, pageHost: string) {
  // A secure page may only open a secure connection.
  if (pageProtocol === "https:") {
    return `wss://${pageHost}:8000/ws`;
  }
  return `ws://${pageHost}:8000/ws`;
}
