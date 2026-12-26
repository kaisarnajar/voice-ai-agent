export function getLoudness(samples: Float32Array) {
  let sumOfSquares = 0;
  for (const sample of samples) {
    sumOfSquares += sample * sample;
  }
  const average = Math.sqrt(sumOfSquares / samples.length);

  // The square root makes soft speech visible too.
  return Math.min(1, Math.sqrt(average) * 1.8);
}

export class LoudnessMeter {
  readonly input: AnalyserNode;
  private samples: Float32Array<ArrayBuffer>;

  constructor(audio: AudioContext) {
    this.input = audio.createAnalyser();
    this.samples = new Float32Array(this.input.fftSize);
  }

  read() {
    this.input.getFloatTimeDomainData(this.samples);
    return getLoudness(this.samples);
  }
}
