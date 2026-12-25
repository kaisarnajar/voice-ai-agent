// The browser runs this file in its own audio thread.
// It receives sound from the microphone and sends full frames to our page.

import { FrameBuilder } from "./pcm.js";

class MicrophoneProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frameBuilder = new FrameBuilder();
  }

  // The browser calls this again and again, with a little new sound each time.
  process(inputs) {
    const microphone = inputs[0];
    const sound = microphone[0]; // the first channel; we only use one

    if (sound) {
      const fullFrames = this.frameBuilder.add(sound);
      for (const frame of fullFrames) {
        this.port.postMessage(frame); // send it to our page
      }
    }

    return true; // "keep calling me"
  }
}

registerProcessor("microphone-processor", MicrophoneProcessor);
