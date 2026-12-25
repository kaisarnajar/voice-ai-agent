import { Controls } from "@/components/Controls";
import { Details } from "@/components/Details";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform, type WaveMood } from "@/components/Waveform";
import { useMicrophone } from "@/hooks/useMicrophone";
import type { TurnState, Voice } from "@/hooks/useVoiceAgent";
import type { Status } from "@/lib/connection";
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

  // The waveform draws the voice of whoever is talking.
  const isUserTalking = voice.turnState === "listening";
  const readLoudness = isUserTalking
    ? microphone.readLoudness
    : voice.readLoudness;

  return (
    <section className="stage">
      <header className="stage-header">
        <h1 className="stage-name">Voice AI Agent</h1>
        <StatusBadge status={status} />
      </header>

      <Waveform
        mood={chooseMood(status, voice.turnState)}
        readLoudness={readLoudness}
      />

      {/* aria-live: screen readers announce this text when it changes. */}
      <div className="stage-message" aria-live="polite">
        <p className="stage-title">{title}</p>
        <p className="stage-text">
          {text} {errorMessage}
        </p>
      </div>

      <div className="stage-buttons">
        <Controls voice={voice} microphone={microphone} />
      </div>

      <Details speed={speed} roundTrip={roundTrip} />
    </section>
  );
}

function chooseMood(status: Status, turnState: TurnState): WaveMood {
  if (status === "connecting") return "waiting";
  if (status !== "connected") return "off";
  if (turnState === "thinking") return "waiting";
  if (turnState === "idle") return "calm";
  return "live"; // somebody is talking
}
