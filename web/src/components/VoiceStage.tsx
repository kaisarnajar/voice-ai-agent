"use client"; // this part runs in the browser, because it opens a connection

import { useState } from "react";
import { Button } from "@/components/Button";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";
import { startMicrophone } from "@/lib/capture";
import { STATUS_INFO } from "@/lib/connection";
import { explainMicrophoneError } from "@/lib/microphoneErrors";
import styles from "./VoiceStage.module.css";

type MicrophoneState = "off" | "starting" | "on" | "failed";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage() {
  const { status, errorMessage, retry } = useVoiceSocket();
  const [microphone, setMicrophone] = useState<MicrophoneState>("off");
  const [microphoneErrorName, setMicrophoneErrorName] = useState("");
  const isConnected = status === "connected";

  async function start() {
    setMicrophone("starting");
    try {
      await startMicrophone(createFrameLogger());
      setMicrophone("on");
    } catch (error) {
      console.warn("The microphone did not start:", error);
      setMicrophoneErrorName(error instanceof Error ? error.name : "");
      setMicrophone("failed");
    }
  }

  const info = STATUS_INFO[status];
  let title = info.title;
  let text = info.text;
  if (isConnected && microphone === "starting") {
    title = "May I listen?";
    text = "Allow the microphone when your browser asks.";
  }
  if (isConnected && microphone === "on") {
    title = "Microphone on.";
    text =
      "Your voice stays in this browser for now. Reload the page to turn the microphone off.";
  }
  if (isConnected && microphone === "failed") {
    const problem = explainMicrophoneError(microphoneErrorName);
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
        {isConnected && microphone === "off" && (
          <Button onClick={start}>Start</Button>
        )}
        {isConnected && microphone === "failed" && (
          <Button onClick={start}>Try again</Button>
        )}
      </div>
    </section>
  );
}

/** For now we only show in the console that frames arrive, once per second. */
function createFrameLogger() {
  let frameCount = 0;

  return (frame: Int16Array) => {
    frameCount += 1;
    if (frameCount % 50 === 0) {
      console.log(`${frameCount} frames, ${frame.byteLength} bytes each`);
    }
  };
}
