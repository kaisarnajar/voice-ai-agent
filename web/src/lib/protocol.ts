import type { Marks } from "./timing.ts";

export const SAMPLES_PER_SECOND = 16000;

export type AudioFrame = Int16Array<ArrayBuffer>;

export const HELLO = {
  type: "hello",
  version: 22,
  encoding: "pcm16",
  sample_rate: SAMPLES_PER_SECOND,
  channels: 1,
};

export type ClientMessage =
  | { type: "start" }
  | { type: "sound_started"; reply_id: number; seconds_from_now: number }
  | { type: "playback_done"; reply_id: number }
  | { type: "playback_stopped"; reply_id: number; heard_seconds: number }
  | { type: "mute"; is_muted: boolean }
  | { type: "typing" }
  | { type: "typed_text"; text: string; heard_seconds: number }
  | { type: "stop"; heard_seconds: number };

export type TurnState = "listening" | "user_speaking" | "thinking" | "speaking";

export type ServerMessage =
  | { type: "ready"; version: number }
  | { type: "pong"; t: number }
  | { type: "stats"; frames: number; bytes: number }
  | { type: "state"; state: TurnState }
  | { type: "live_text"; text: string }
  | { type: "activity"; text: string }
  | { type: "question"; text: string }
  | { type: "sentence"; text: string }
  | { type: "audio_start"; reply_id: number; sample_rate: number; marks: Marks }
  | { type: "answer_start"; marks: Marks }
  | { type: "pause" }
  | { type: "resume" }
  | { type: "stop_playback"; reply_id: number }
  | { type: "turn_done"; reply_id: number; needs_yes: boolean }
  | { type: "call_ended"; reason: string }
  | { type: "turn_failed"; message: string }
  | { type: "error"; message: string };

const REPLY_ID_BYTES = 4; // in front of each piece of sound

export function readSoundMessage(data: ArrayBuffer) {
  const replyId = new DataView(data).getUint32(0);
  const sound = data.slice(REPLY_ID_BYTES);
  return { replyId, sound };
}

export function getServerUrl(pageProtocol: string, pageHost: string) {
  // A secure page may only open a secure connection.
  if (pageProtocol === "https:") {
    return `wss://${pageHost}:8000/ws`;
  }
  return `ws://${pageHost}:8000/ws`;
}
