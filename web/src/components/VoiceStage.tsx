"use client"; // this part runs in the browser, because it opens a connection

import { Button } from "@/components/Button";
import { Stats } from "@/components/Stats";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useMicrophone } from "@/hooks/useMicrophone";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";
import { STATUS_INFO } from "@/lib/connection";
import { explainMicrophoneError } from "@/lib/microphoneErrors";
import styles from "./VoiceStage.module.css";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage() {
  const { status, errorMessage, retry, sendFrame, speed, roundTrip } =
    useVoiceSocket();
  const isConnected = status === "connected";
  const microphone = useMicrophone(isConnected, sendFrame);

  const info = STATUS_INFO[status];
  let title = info.title;
  let text = info.text;
  if (isConnected && microphone.state === "starting") {
    title = "May I listen?";
    text = "Allow the microphone when your browser asks.";
  }
  if (isConnected && microphone.state === "on") {
    title = "Microphone on.";
    text = "Your voice is going to the server.";
  }
  if (isConnected && microphone.state === "failed") {
    const problem = explainMicrophoneError(microphone.errorName);
    title = problem.title;
    text = problem.text;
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
            {text} {errorMessage}
          </p>
        </div>
        {info.canRetry && <Button onClick={retry}>Try again</Button>}
        {isConnected && microphone.state === "off" && (
          <Button onClick={microphone.start}>Start</Button>
        )}
        {isConnected && microphone.state === "on" && (
          <Button onClick={microphone.stop}>Stop</Button>
        )}
        {isConnected && microphone.state === "failed" && (
          <Button onClick={microphone.start}>Try again</Button>
        )}
      </div>

      {isConnected && <Stats speed={speed} roundTrip={roundTrip} />}
    </section>
  );
}
