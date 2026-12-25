// Plays the agent's voice.

import { LoudnessMeter } from "./loudness.ts";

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

/** Make this when the user clicks: browsers block sound before a click. */
export class Speaker {
  private audio = new AudioContext();
  private meter = new LoudnessMeter(this.audio);
  private playing: AudioBufferSourceNode | null = null;

  constructor() {
    // The sound goes through the meter to the speakers.
    this.meter.input.connect(this.audio.destination);
  }

  /** Plays one clip. A clip that is still playing stops first. */
  play(sound: ArrayBuffer, sampleRate: number, onEnd: () => void) {
    this.stop();
    const decimals = toDecimals(sound);

    // The clip knows its own rate, so it plays at the right speed and pitch.
    const clip = this.audio.createBuffer(1, decimals.length, sampleRate);
    clip.copyToChannel(decimals, 0);

    this.playing = this.audio.createBufferSource();
    this.playing.buffer = clip;
    this.playing.onended = onEnd;
    this.playing.connect(this.meter.input);
    this.playing.start();
  }

  /** How loud is the agent right now? From 0 to 1. */
  readLoudness() {
    return this.meter.read();
  }

  stop() {
    if (!this.playing) return;
    this.playing.onended = null; // it did not reach its end
    this.playing.stop();
    this.playing = null;
  }

  close() {
    this.stop();
    this.audio.close();
  }
}
