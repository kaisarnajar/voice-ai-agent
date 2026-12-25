import { Controls } from "@/components/Controls";
import { Stats } from "@/components/Stats";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useMicrophone } from "@/hooks/useMicrophone";
import type { Voice } from "@/hooks/useVoiceAgent";
import { chooseMessage } from "@/lib/stageMessage";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage({ voice }: { voice: Voice }) {
  const { status, errorMessage, speed, roundTrip, sendFrame } =
    voice.connection;
  const isConnected = status === "connected";
  const microphone = useMicrophone(isConnected, sendFrame, voice.stopTalking);

  const { title, text } = chooseMessage({
    status,
    microphoneState: microphone.state,
    microphoneError: microphone.errorName,
    turnState: voice.turnState,
    turnError: voice.turnError,
  });

  return (
    <section className="stage">
      <header className="stage-header">
        <h1 className="stage-name">Voice AI Agent</h1>
        <StatusBadge status={status} />
      </header>

      <Waveform status={status} />

      <div className="stage-message">
        {/* aria-live: screen readers announce this text when it changes. */}
        <div aria-live="polite">
          <p className="stage-title">{title}</p>
          <p className="stage-text">
            {text} {errorMessage}
          </p>
        </div>
        <Controls voice={voice} microphone={microphone} />
      </div>

      {isConnected && <Stats speed={speed} roundTrip={roundTrip} />}
    </section>
  );
}
