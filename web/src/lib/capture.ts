// Opens the microphone and turns its sound into frames for the server.

const SAMPLES_PER_SECOND = 16000; // the server expects this rate

const MICROPHONE_SETTINGS = {
  channelCount: 1,
  echoCancellation: true, // remove the agent's own voice from the speakers
  noiseSuppression: true, // reduce background noise
  autoGainControl: true, // even out quiet and loud voices
};

type MicrophoneEvents = {
  onFrame: (frame: Int16Array<ArrayBuffer>) => void; // 50 times per second
  onLost: () => void; // the microphone was unplugged or turned off
};

/** One use of the microphone. Make a new one each time the user starts. */
export class Microphone {
  isStopped = false;
  private audio: AudioContext | null = null;
  private stream: MediaStream | null = null;

  async start({ onFrame, onLost }: MicrophoneEvents) {
    // 1. Load our converter into the browser's audio thread.
    this.audio = new AudioContext({ sampleRate: SAMPLES_PER_SECOND });
    await this.audio.audioWorklet.addModule("/worklet.js");

    // It only receives sound and plays nothing, so it has no outputs.
    const converter = new AudioWorkletNode(this.audio, "microphone-processor", {
      numberOfOutputs: 0,
    });
    converter.port.onmessage = (event) => onFrame(event.data);

    // 2. Ask for the microphone. The user sees the permission question here.
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: MICROPHONE_SETTINGS,
    });

    // stop() may have been called while the user was still deciding.
    if (this.isStopped) {
      this.releaseMicrophone();
      return;
    }

    // 3. Send the microphone's sound into the converter.
    this.audio.createMediaStreamSource(this.stream).connect(converter);

    // The browser tells us when the microphone disappears.
    for (const track of this.stream.getAudioTracks()) {
      track.onended = onLost;
      // It may ignore some of our settings, so show what we really got.
      console.log("Microphone settings:", track.getSettings());
    }
  }

  stop() {
    if (this.isStopped) return;
    this.isStopped = true;
    this.releaseMicrophone();
    this.audio?.close();
  }

  /** The browser's microphone light goes off here. */
  private releaseMicrophone() {
    for (const track of this.stream?.getTracks() ?? []) {
      track.stop();
    }
  }
}
