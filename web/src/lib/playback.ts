import { LoudnessMeter } from "./loudness.ts";

export const VOICE_RATE = 24000; // samples per second
const START_DELAY = 0.1; // seconds, so a slightly late piece makes no gap

export function toDecimals(sound: ArrayBuffer) {
  const wholeNumbers = new Int16Array(sound);
  const decimals = new Float32Array(wholeNumbers.length);
  for (let i = 0; i < wholeNumbers.length; i++) {
    decimals[i] = wholeNumbers[i] / 32768;
  }
  return decimals;
}

export class SampleReader {
  private leftover = new Uint8Array(0); // half a sample, if a piece ends in its middle

  read(piece: ArrayBuffer) {
    const bytes = new Uint8Array(this.leftover.length + piece.byteLength);
    bytes.set(this.leftover);
    bytes.set(new Uint8Array(piece), this.leftover.length);

    const completeBytes = bytes.length - (bytes.length % 2);
    this.leftover = bytes.slice(completeBytes);
    return toDecimals(bytes.slice(0, completeBytes).buffer);
  }
}

export class Schedule {
  gaps = 0;
  private nextStart: number | null = null;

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

// Create it after a click: browsers block sound before that.
export class Speaker {
  isActive = false;

  // The rate of the voice avoids small clicks between the pieces.
  private audio = new AudioContext({ sampleRate: VOICE_RATE });
  private meter = new LoudnessMeter(this.audio);

  private reader = new SampleReader();
  private schedule = new Schedule();
  private playing = new Set<AudioBufferSourceNode>();
  private sampleRate = VOICE_RATE;
  private isComplete = false;
  private onEnd = () => {};

  constructor() {
    this.meter.input.connect(this.audio.destination);
  }

  start(sampleRate: number, onEnd: () => void) {
    this.stop();
    this.reader = new SampleReader();
    this.schedule = new Schedule();
    this.sampleRate = sampleRate;
    this.onEnd = onEnd;
    this.isComplete = false;
    this.isActive = true;
  }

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
