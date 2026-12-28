import { CallTime } from "@/components/CallTime";
import { Controls } from "@/components/Controls";
import { Details } from "@/components/Details";
import { StatusBadge } from "@/components/StatusBadge";
import { TextInput } from "@/components/TextInput";
import { Waveform, type WaveMood } from "@/components/Waveform";
import { useMicrophone } from "@/hooks/useMicrophone";
import type { Voice } from "@/hooks/useVoiceAgent";
import type { Status } from "@/lib/connection";
import type { TurnState } from "@/lib/protocol";
import { chooseMessage } from "@/lib/stageMessage";

export function VoiceStage({ voice }: { voice: Voice }) {
  const { status, errorMessage, speed, roundTrip, sendFrame } =
    voice.connection;
  const isConnected = status === "connected";
  const microphone = useMicrophone(isConnected && voice.endReason === null, {
    onStart: voice.startListening,
    onFrame: sendFrame,
    onMute: voice.noteMute,
    onLost: voice.stop,
  });

  const { title, text } = chooseMessage({
    status,
    microphoneState: microphone.state,
    microphoneError: microphone.errorName,
    isMuted: microphone.state === "on" && microphone.isMuted,
    turnState: voice.turnState,
    activity: voice.activity,
    turnError: voice.turnError,
    endReason: voice.endReason,
  });

  const isUserTalking = voice.turnState === "user_speaking";
  const readLoudness = isUserTalking
    ? microphone.readLoudness
    : voice.readLoudness;

  return (
    <section className="stage">
      <header className="stage-header">
        <h1 className="stage-name">Voice AI Agent</h1>
        {microphone.state === "on" && <CallTime />}
        <StatusBadge status={status} />
      </header>

      <Waveform
        mood={chooseMood(status, voice.turnState)}
        readLoudness={readLoudness}
      />

      <div className="stage-message" aria-live="polite">
        <p className="stage-title">{title}</p>
        <p className="stage-text">
          {text} {errorMessage}
        </p>
      </div>

      <div className="stage-buttons">
        <Controls voice={voice} microphone={microphone} />
        {microphone.state === "on" && (
          <TextInput onType={voice.noteTyping} onSend={voice.sendText} />
        )}
      </div>

      <Details speed={speed} roundTrip={roundTrip} />
    </section>
  );
}

function chooseMood(status: Status, turnState: TurnState): WaveMood {
  if (status === "connecting") return "waiting";
  if (status !== "connected") return "off";
  if (turnState === "thinking") return "waiting";
  if (turnState === "listening") return "calm";
  return "live";
}
