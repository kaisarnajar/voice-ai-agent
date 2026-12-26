import { FrameBuilder } from "./pcm.js";

class MicrophoneProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.frameBuilder = new FrameBuilder();
  }

  process(inputs) {
    const microphone = inputs[0];
    const sound = microphone[0];

    if (sound) {
      const fullFrames = this.frameBuilder.add(sound);
      for (const frame of fullFrames) {
        this.port.postMessage(frame);
      }
    }

    return true; // keep calling us
  }
}

registerProcessor("microphone-processor", MicrophoneProcessor);
