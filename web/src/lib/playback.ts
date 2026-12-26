import { LoudnessMeter } from "./loudness.ts";

export const VOICE_RATE = 24000; // samples per second
const START_DELAY = 0.1; // seconds, so a slightly late piece makes no gap
const FADE_SECONDS = 0.03; // a sudden cut would make a click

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
  private pieces: { start: number; duration: number }[] = [];

  add(now: number, duration: number) {
    let start = this.nextStart;
    if (start === null) {
      start = now + START_DELAY;
    } else if (start < now) {
      this.gaps += 1;
      start = now + START_DELAY;
    }
    this.nextStart = start + duration;
    this.pieces.push({ start, duration });
    return start;
  }

  countHeardSeconds(now: number) {
    let heardSeconds = 0;
    for (const piece of this.pieces) {
      const secondsSinceStart = Math.max(0, now - piece.start);
      heardSeconds += Math.min(secondsSinceStart, piece.duration);
    }
    return heardSeconds;
  }
}

export class Speaker {
  private replyId: number | null = null; // null while nothing is playing

  // The rate of the voice avoids small clicks between the pieces.
  private audio = new AudioContext({ sampleRate: VOICE_RATE });
  private meter = new LoudnessMeter(this.audio);
  private volume = this.makeVolume();

  private reader = new SampleReader();
  private schedule = new Schedule();
  private playing = new Set<AudioBufferSourceNode>();
  private sampleRate = VOICE_RATE;
  private isComplete = false;
  private onEnd = () => {};

  constructor() {
    this.meter.input.connect(this.audio.destination);
  }

  start(replyId: number, sampleRate: number, onEnd: () => void) {
    this.stop();
    this.reader = new SampleReader();
    this.sampleRate = sampleRate;
    this.onEnd = onEnd;
    this.isComplete = false;
    this.replyId = replyId;
  }

  private makeVolume() {
    const volume = this.audio.createGain();
    volume.connect(this.meter.input);
    return volume;
  }

  add(replyId: number, sound: ArrayBuffer) {
    if (replyId !== this.replyId) return;
    const decimals = this.reader.read(sound);
    if (decimals.length === 0) return;

    const clip = this.audio.createBuffer(1, decimals.length, this.sampleRate);
    clip.copyToChannel(decimals, 0);

    const piece = this.audio.createBufferSource();
    piece.buffer = clip;
    piece.connect(this.volume);
    piece.onended = () => {
      this.playing.delete(piece);
      this.checkEnd();
    };
    this.playing.add(piece);
    piece.start(this.schedule.add(this.audio.currentTime, clip.duration));
  }

  finish(replyId: number) {
    if (replyId !== this.replyId) return;
    this.isComplete = true;
    if (this.schedule.gaps > 0) {
      console.warn("Gaps in the agent's voice:", this.schedule.gaps);
    }
    this.checkEnd();
  }

  private checkEnd() {
    if (!this.isComplete || this.playing.size > 0) return;
    this.replyId = null;
    this.onEnd();
  }

  // Stopping the clock keeps every piece at its place.
  pause() {
    this.audio.suspend();
  }

  resume() {
    this.audio.resume();
  }

  private isPaused() {
    return this.audio.state === "suspended";
  }

  readLoudness() {
    if (this.isPaused()) return 0; // the meter keeps its last value
    return this.meter.read();
  }

  stop() {
    const heardSeconds = this.schedule.countHeardSeconds(this.audio.currentTime);
    this.dropSound();
    this.resume(); // the next answer must not start paused
    return heardSeconds;
  }

  close() {
    this.dropSound();
    this.audio.close();
  }

  private dropSound() {
    const now = this.audio.currentTime;
    const silentAt = this.isPaused() ? now : now + FADE_SECONDS;

    this.volume.gain.setValueAtTime(1, now);
    this.volume.gain.linearRampToValueAtTime(0, silentAt);
    for (const piece of this.playing) {
      piece.onended = null; // it did not reach its end
      piece.stop(silentAt);
    }

    this.replyId = null;
    this.playing.clear();
    this.schedule = new Schedule();
    this.volume = this.makeVolume(); // the old one stays silent
  }
}
