// Plays the agent's voice.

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
  private playing: AudioBufferSourceNode | null = null;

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
    this.playing.connect(this.audio.destination);
    this.playing.start();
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
