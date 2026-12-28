import { Button } from "@/components/Button";
import type { MicrophoneControl } from "@/hooks/useMicrophone";
import type { Voice } from "@/hooks/useVoiceAgent";
import { STATUS_INFO } from "@/lib/connection";

type ControlsProps = {
  voice: Voice;
  microphone: MicrophoneControl;
};

export function Controls({ voice, microphone }: ControlsProps) {
  const { status } = voice.connection;

  function start() {
    voice.allowSound();
    microphone.start();
  }

  function stop() {
    microphone.stop();
    voice.stop();
  }

  if (STATUS_INFO[status].canRetry) {
    return <Button onClick={voice.retry}>Try again</Button>;
  }
  if (status !== "connected") return null;

  if (microphone.state === "off") {
    return <Button onClick={start}>Start</Button>;
  }
  if (microphone.state === "failed") {
    return <Button onClick={start}>Try again</Button>;
  }
  if (microphone.state === "on") {
    return (
      <>
        <Button onClick={stop} isQuiet>
          Stop
        </Button>
        <Button onClick={microphone.toggleMute} isQuiet>
          {microphone.isMuted ? "Unmute" : "Mute"}
        </Button>
      </>
    );
  }
  return null;
}
