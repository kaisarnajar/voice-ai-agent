// The microphone gives us sound as decimals between -1 and 1.
// The server wants whole numbers, packed into frames of 320.

export const SAMPLES_PER_FRAME = 320; // 20 ms of sound

// The smallest and largest numbers that fit in 16 bits.
const LOWEST = -32768;
const HIGHEST = 32767;

/** Example: 0.5 becomes 16384. */
export function toWholeNumber(decimal) {
  const wholeNumber = Math.round(decimal * 32768);

  if (wholeNumber < LOWEST) return LOWEST;
  if (wholeNumber > HIGHEST) return HIGHEST;
  return wholeNumber;
}

/** Collects samples until there are enough for a full frame. */
export class FrameBuilder {
  constructor() {
    this.startNewFrame();
  }

  startNewFrame() {
    this.frame = new Int16Array(SAMPLES_PER_FRAME);
    this.samplesInFrame = 0;
  }

  /** Adds some sound. Returns the frames that became full, often none. */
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
