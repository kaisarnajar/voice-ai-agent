// Plays the agent's voice. It arrives in small pieces that must sound like one.

import { LoudnessMeter } from "./loudness.ts";

export const VOICE_RATE = 24000; // samples per second in the agent's voice
const START_DELAY = 0.1; // seconds, so a slightly late piece makes no gap

/**
 * The server sends sound as 16-bit whole numbers. The browser plays decimals
 * between -1 and 1. Example: 16384 becomes 0.5.
 */
export function toDecimals(sound: ArrayBuffer) {
  const wholeNumbers = new Int16Array(sound);
  const decimals = new Float32Array(wholeNumbers.length);
  for (let i = 0; i < wholeNumbers.length; i++) {
    decimals[i] = wholeNumbers[i] / 32768;
  }
  return decimals;
}

/** One sample has 2 bytes, but a piece may end in the middle of a sample. */
export class SampleReader {
  private leftover = new Uint8Array(0); // empty, or the first half of a sample

  read(piece: ArrayBuffer) {
    const bytes = new Uint8Array(this.leftover.length + piece.byteLength);
    bytes.set(this.leftover);
    bytes.set(new Uint8Array(piece), this.leftover.length);

    const completeBytes = bytes.length - (bytes.length % 2);
    this.leftover = bytes.slice(completeBytes); // for the next piece
    return toDecimals(bytes.slice(0, completeBytes).buffer);
  }
}

/** Decides when each piece starts: exactly when the one before it ends. */
export class Schedule {
  gaps = 0; // how often a piece came too late
  private nextStart: number | null = null; // null before the first piece

  /** All times are in seconds. Returns the start time of this piece. */
  add(now: number, duration: number) {
    let start = this.nextStart;
    if (start === null) {
      start = now + START_DELAY;
    } else if (start < now) {
      this.gaps += 1;
      start = now + START_DELAY;
    }
    this.nextStart = start + duration;
    return start;
  }
}

/** Make this when the user clicks: browsers block sound before a click. */
export class Speaker {
  isActive = false; // false when the user stopped the answer

  // With the rate of the voice, the browser does not have to convert each piece
  // on its own. That could make small clicks between them.
  private audio = new AudioContext({ sampleRate: VOICE_RATE });
  private meter = new LoudnessMeter(this.audio);

  // These belong to one answer.
  private reader = new SampleReader();
  private schedule = new Schedule();
  private playing = new Set<AudioBufferSourceNode>();
  private sampleRate = VOICE_RATE;
  private isComplete = false; // no more pieces will come
  private onEnd = () => {};

  constructor() {
    // The sound goes through the meter to the speakers.
    this.meter.input.connect(this.audio.destination);
  }

  /** Get ready for a new answer. One that is still playing stops first. */
  start(sampleRate: number, onEnd: () => void) {
    this.stop();
    this.reader = new SampleReader();
    this.schedule = new Schedule();
    this.sampleRate = sampleRate;
    this.onEnd = onEnd;
    this.isComplete = false;
    this.isActive = true;
  }

  /** Play the next piece, right after the one before it. */
  add(sound: ArrayBuffer) {
    if (!this.isActive) return;
    const decimals = this.reader.read(sound);
    if (decimals.length === 0) return;

    const clip = this.audio.createBuffer(1, decimals.length, this.sampleRate);
    clip.copyToChannel(decimals, 0);

    const piece = this.audio.createBufferSource();
    piece.buffer = clip;
    piece.connect(this.meter.input);
    piece.onended = () => {
      this.playing.delete(piece);
      this.checkEnd();
    };
    this.playing.add(piece);
    piece.start(this.schedule.add(this.audio.currentTime, clip.duration));
  }

  /** No more pieces will come. onEnd runs after the last one has played. */
  finish() {
    if (!this.isActive) return;
    this.isComplete = true;
    if (this.schedule.gaps > 0) {
      console.warn("Gaps in the agent's voice:", this.schedule.gaps);
    }
    this.checkEnd();
  }

  private checkEnd() {
    if (!this.isComplete || this.playing.size > 0) return;
    this.isActive = false;
    this.onEnd();
  }

  /** How loud is the agent right now? From 0 to 1. */
  readLoudness() {
    return this.meter.read();
  }

  stop() {
    this.isActive = false;
    for (const piece of this.playing) {
      piece.onended = null; // it did not reach its end
      piece.stop();
    }
    this.playing.clear();
  }

  close() {
    this.stop();
    this.audio.close();
  }
}
