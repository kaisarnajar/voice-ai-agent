import { LoudnessMeter } from "./loudness.ts";
import { SampleReader } from "./samples.ts";
import { Schedule } from "./schedule.ts";

export const VOICE_RATE = 24000; // samples per second
const FADE_SECONDS = 0.03; // a sudden cut would make a click

export type SpeakerEvents = {
  onStart: (secondsFromNow: number) => void;
  onEnd: () => void;
};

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
  private hasSound = false;
  private events: SpeakerEvents = { onStart() {}, onEnd() {} };

  constructor() {
    this.meter.input.connect(this.audio.destination);
  }

  start(replyId: number, sampleRate: number, events: SpeakerEvents) {
    this.stop();
    this.reader = new SampleReader();
    this.sampleRate = sampleRate;
    this.events = events;
    this.hasSound = false;
    this.isComplete = false;
    this.replyId = replyId;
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
    const startTime = this.schedule.add(this.audio.currentTime, clip.duration);
    piece.start(startTime);
    this.reportStart(startTime);
  }

  private reportStart(startTime: number) {
    if (this.hasSound) return;
    this.hasSound = true;
    // Headphones can add a delay, and some browsers do not report it.
    const deviceDelay = this.audio.outputLatency ?? 0;
    this.events.onStart(startTime - this.audio.currentTime + deviceDelay);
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
    this.events.onEnd();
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

  private makeVolume() {
    const volume = this.audio.createGain();
    volume.connect(this.meter.input);
    return volume;
  }

  private dropSound() {
    if (this.playing.size > 0) this.fadeOut();
    this.replyId = null;
    this.schedule = new Schedule();
  }

  private fadeOut() {
    const now = this.audio.currentTime;
    const silentAt = this.isPaused() ? now : now + FADE_SECONDS;

    const oldVolume = this.volume;
    oldVolume.gain.setValueAtTime(1, now);
    oldVolume.gain.linearRampToValueAtTime(0, silentAt);
    for (const piece of this.playing) {
      piece.onended = null; // it did not reach its end
      piece.stop(silentAt);
    }

    // Only after the fade, because an earlier cut would make a click.
    const lastPiece = [...this.playing].at(-1);
    if (lastPiece) lastPiece.onended = () => oldVolume.disconnect();

    this.playing.clear();
    this.volume = this.makeVolume();
  }
}
