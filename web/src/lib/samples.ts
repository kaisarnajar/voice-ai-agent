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
