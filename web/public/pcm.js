const SAMPLES_PER_FRAME = 320; // 20 ms

// The limits of 16 bits.
const LOWEST = -32768;
const HIGHEST = 32767;

export function toWholeNumber(decimal) {
  const wholeNumber = Math.round(decimal * 32768);

  if (wholeNumber < LOWEST) return LOWEST;
  if (wholeNumber > HIGHEST) return HIGHEST;
  return wholeNumber;
}

export class FrameBuilder {
  constructor() {
    this.startNewFrame();
  }

  startNewFrame() {
    this.frame = new Int16Array(SAMPLES_PER_FRAME);
    this.samplesInFrame = 0;
  }

  add(decimals) {
    const fullFrames = [];

    for (const decimal of decimals) {
      this.frame[this.samplesInFrame] = toWholeNumber(decimal);
      this.samplesInFrame += 1;

      if (this.samplesInFrame === SAMPLES_PER_FRAME) {
        fullFrames.push(this.frame);
        this.startNewFrame();
      }
    }

    return fullFrames;
  }
}
