"use client"; // this part runs in the browser, because it opens a connection

import { Button } from "@/components/Button";
import { Stats } from "@/components/Stats";
import { StatusBadge } from "@/components/StatusBadge";
import { TalkButton } from "@/components/TalkButton";
import { Waveform } from "@/components/Waveform";
import { useMicrophone, type MicrophoneState } from "@/hooks/useMicrophone";
import { useVoiceSocket, type TurnState } from "@/hooks/useVoiceSocket";
import { STATUS_INFO, type Status } from "@/lib/connection";
import { explainMicrophoneError } from "@/lib/microphoneErrors";
import styles from "./VoiceStage.module.css";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage() {
  const voice = useVoiceSocket();
  const { status } = voice;
  const isConnected = status === "connected";
  const microphone = useMicrophone(
    isConnected,
    voice.sendFrame,
    voice.stopTalking,
  );

  const { title, text } = chooseMessage(
    status,
    microphone.state,
    microphone.errorName,
    voice.turnState,
    voice.turnError,
  );

  function stop() {
    voice.stopSpeaking();
    microphone.stop();
  }

  return (
    <section className={styles.stage}>
      <header className={styles.header}>
        <h1 className={styles.name}>Voice AI Agent</h1>
        <StatusBadge status={status} />
      </header>

      <Waveform status={status} />

      <div className={styles.message}>
        {/* aria-live: screen readers announce this text when it changes. */}
        <div aria-live="polite">
          <p className={styles.title}>{title}</p>
          <p className={styles.text}>
            {text} {voice.errorMessage}
          </p>
        </div>
        {STATUS_INFO[status].canRetry && (
          <Button onClick={voice.retry}>Try again</Button>
        )}
        {isConnected && (
          <>
            {microphone.state === "off" && (
              <Button onClick={microphone.start}>Start</Button>
            )}
            {microphone.state === "on" && (
              <div className={styles.buttons}>
                <TalkButton
                  isBusy={voice.turnState === "thinking"}
                  onPress={voice.startTalking}
                  onRelease={voice.stopTalking}
                />
                <Button onClick={stop} isQuiet>
                  Stop
                </Button>
              </div>
            )}
            {microphone.state === "failed" && (
              <Button onClick={microphone.start}>Try again</Button>
            )}
          </>
        )}
      </div>

      {isConnected && (
        <Stats speed={voice.speed} roundTrip={voice.roundTrip} />
      )}
    </section>
  );
}

/** The big text and its explanation. The connection matters most. */
function chooseMessage(
  status: Status,
  microphoneState: MicrophoneState,
  errorName: string,
  turnState: TurnState,
  turnError: string,
) {
  if (status !== "connected") return STATUS_INFO[status];

  if (microphoneState === "starting") {
    return {
      title: "May I listen?",
      text: "Allow the microphone when your browser asks.",
    };
  }
  if (microphoneState === "failed") return explainMicrophoneError(errorName);

  if (turnState === "listening") {
    return { title: "I’m listening.", text: "Let go when you are done." };
  }
  if (turnState === "thinking") {
    return { title: "Let me think…", text: "The answer is on its way." };
  }
  if (turnState === "speaking") {
    return {
      title: "Speaking.",
      text: "To ask something else, just hold the button again.",
    };
  }
  if (turnError) return { title: "Sorry.", text: turnError };

  if (microphoneState === "on") {
    return {
      title: "Ask away.",
      text: "Hold the button, speak, then let go.",
    };
  }

  return STATUS_INFO.connected;
}
