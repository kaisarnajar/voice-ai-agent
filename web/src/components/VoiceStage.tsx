"use client"; // this part runs in the browser, because it opens a connection

import { Button } from "@/components/Button";
import { Stats } from "@/components/Stats";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useMicrophone, type MicrophoneState } from "@/hooks/useMicrophone";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";
import { STATUS_INFO, type Status } from "@/lib/connection";
import { explainMicrophoneError } from "@/lib/microphoneErrors";
import styles from "./VoiceStage.module.css";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage() {
  const { status, errorMessage, retry, sendFrame, speed, roundTrip } =
    useVoiceSocket();
  const isConnected = status === "connected";
  const microphone = useMicrophone(isConnected, sendFrame);

  const { title, text } = chooseMessage(
    status,
    microphone.state,
    microphone.errorName,
  );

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
            {text} {errorMessage}
          </p>
        </div>
        {STATUS_INFO[status].canRetry && <Button onClick={retry}>Try again</Button>}
        {isConnected && (
          <>
            {microphone.state === "off" && (
              <Button onClick={microphone.start}>Start</Button>
            )}
            {microphone.state === "on" && (
              <Button onClick={microphone.stop}>Stop</Button>
            )}
            {microphone.state === "failed" && (
              <Button onClick={microphone.start}>Try again</Button>
            )}
          </>
        )}
      </div>

      {isConnected && <Stats speed={speed} roundTrip={roundTrip} />}
    </section>
  );
}

/** The big text and its explanation. The connection matters most. */
function chooseMessage(
  status: Status,
  microphoneState: MicrophoneState,
  errorName: string,
) {
  if (status !== "connected") return STATUS_INFO[status];

  if (microphoneState === "starting") {
    return {
      title: "May I listen?",
      text: "Allow the microphone when your browser asks.",
    };
  }
  if (microphoneState === "on") {
    return {
      title: "Microphone on.",
      text: "Your voice is going to the server.",
    };
  }
  if (microphoneState === "failed") return explainMicrophoneError(errorName);

  return STATUS_INFO.connected;
}
