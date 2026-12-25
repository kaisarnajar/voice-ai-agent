import { Button } from "@/components/Button";
import { TalkButton } from "@/components/TalkButton";
import type { MicrophoneControl } from "@/hooks/useMicrophone";
import type { Voice } from "@/hooks/useVoiceAgent";
import { STATUS_INFO } from "@/lib/connection";

type ControlsProps = {
  voice: Voice;
  microphone: MicrophoneControl;
};

/** The buttons that make sense right now. */
export function Controls({ voice, microphone }: ControlsProps) {
  const { status } = voice.connection;

  function stop() {
    voice.stopSpeaking();
    microphone.stop();
  }

  if (STATUS_INFO[status].canRetry) {
    return <Button onClick={voice.retry}>Try again</Button>;
  }
  if (status !== "connected") return null;

  if (microphone.state === "off") {
    return <Button onClick={microphone.start}>Start</Button>;
  }
  if (microphone.state === "failed") {
    return <Button onClick={microphone.start}>Try again</Button>;
  }
  if (microphone.state === "on") {
    return (
      <>
        <TalkButton
          isBusy={voice.turnState === "thinking"}
          onPress={voice.startTalking}
          onRelease={voice.stopTalking}
        />
        <Button onClick={stop} isQuiet>
          Stop
        </Button>
        <p className="space-bar-hint">or hold the space bar</p>
      </>
    );
  }
  return null; // the browser is asking for the microphone
}
