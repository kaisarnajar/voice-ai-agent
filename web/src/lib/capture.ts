// Opens the microphone and turns its sound into frames for the server.

const SAMPLES_PER_SECOND = 16000; // the server expects this rate

const MICROPHONE_SETTINGS = {
  channelCount: 1,
  echoCancellation: true, // remove the agent's own voice from the speakers
  noiseSuppression: true, // reduce background noise
  autoGainControl: true, // even out quiet and loud voices
};

/** Starts listening. Calls onFrame 50 times per second, once for each frame. */
export async function startMicrophone(
  onFrame: (frame: Int16Array<ArrayBuffer>) => void,
) {
  // 1. Load our converter into the browser's audio thread.
  const audio = new AudioContext({ sampleRate: SAMPLES_PER_SECOND });
  await audio.audioWorklet.addModule("/worklet.js");

  // It only receives sound and plays nothing, so it has no outputs.
  const converter = new AudioWorkletNode(audio, "microphone-processor", {
    numberOfOutputs: 0,
  });
  converter.port.onmessage = (event) => onFrame(event.data);

  // 2. Ask for the microphone. The user sees the permission question here.
  let stream: MediaStream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: MICROPHONE_SETTINGS,
    });
  } catch (error) {
    await audio.close(); // no microphone, so we do not need this any more
    throw error;
  }

  // 3. Send the microphone's sound into the converter.
  const microphone = audio.createMediaStreamSource(stream);
  microphone.connect(converter);

  // The browser may ignore some settings, so show what we really got.
  const [track] = stream.getAudioTracks();
  console.log("Microphone settings:", track?.getSettings());
}
