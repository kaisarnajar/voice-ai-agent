import { LoudnessMeter } from "@/lib/loudness";
import { SAMPLES_PER_SECOND, type AudioFrame } from "@/lib/protocol";

const MICROPHONE_SETTINGS = {
  channelCount: 1,
  echoCancellation: true,
  noiseSuppression: true,
  autoGainControl: true,
};

type MicrophoneEvents = {
  onFrame: (frame: AudioFrame) => void;
  onLost: () => void;
};

export class Microphone {
  isStopped = false;
  private audio: AudioContext | null = null;
  private stream: MediaStream | null = null;
  private meter: LoudnessMeter | null = null;

  async start({ onFrame, onLost }: MicrophoneEvents) {
    this.audio = new AudioContext({ sampleRate: SAMPLES_PER_SECOND });
    await this.audio.audioWorklet.addModule("/worklet.js");

    const converter = new AudioWorkletNode(this.audio, "microphone-processor", {
      numberOfOutputs: 0,
    });
    converter.port.onmessage = (event) => onFrame(event.data);

    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: MICROPHONE_SETTINGS,
    });

    // The user may have pressed Stop while the browser was asking.
    if (this.isStopped) {
      this.releaseMicrophone();
      return;
    }

    this.meter = new LoudnessMeter(this.audio);
    const source = this.audio.createMediaStreamSource(this.stream);
    source.connect(converter);
    source.connect(this.meter.input);

    for (const track of this.stream.getAudioTracks()) {
      track.onended = onLost;
      // The browser may ignore some of our settings.
      console.log("Microphone settings:", track.getSettings());
    }
  }

  readLoudness() {
    return this.meter?.read() ?? 0;
  }

  mute(isMuted: boolean) {
    // A muted track goes on as silence, so the server still gets sound.
    for (const track of this.stream?.getTracks() ?? []) {
      track.enabled = !isMuted;
    }
  }

  stop() {
    if (this.isStopped) return;
    this.isStopped = true;
    this.releaseMicrophone();
    this.audio?.close();
  }

  private releaseMicrophone() {
    for (const track of this.stream?.getTracks() ?? []) {
      track.stop();
    }
  }
}
