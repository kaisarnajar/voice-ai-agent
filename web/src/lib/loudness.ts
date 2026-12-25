// Measures how loud a sound is, so the waveform can move with it.

/** From 0 (silent) to 1 (loud). The samples are decimals between -1 and 1. */
export function getLoudness(samples: Float32Array) {
  let sumOfSquares = 0;
  for (const sample of samples) {
    sumOfSquares += sample * sample;
  }
  const average = Math.sqrt(sumOfSquares / samples.length);

  // A normal voice has an average near 0.1, which would look almost flat.
  // The square root lifts quiet sounds, so soft speech is visible too.
  return Math.min(1, Math.sqrt(average) * 1.8);
}

/** Listens to a sound on its way through the browser. */
export class LoudnessMeter {
  readonly input: AnalyserNode; // connect the sound to this
  private samples: Float32Array<ArrayBuffer>;

  constructor(audio: AudioContext) {
    this.input = audio.createAnalyser();
    this.samples = new Float32Array(this.input.fftSize);
  }

  /** How loud is the sound at this moment? */
  read() {
    this.input.getFloatTimeDomainData(this.samples);
    return getLoudness(this.samples);
  }
}
