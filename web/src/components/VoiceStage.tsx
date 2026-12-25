"use client"; // this part runs in the browser, because it opens a connection

import { Button } from "@/components/Button";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";
import { STATUS_INFO } from "@/lib/connection";
import styles from "./VoiceStage.module.css";

/** The main area: the name, the waveform, and what is happening now. */
export function VoiceStage() {
  const { status, errorMessage, retry } = useVoiceSocket();
  const info = STATUS_INFO[status];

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
          <p className={styles.title}>{info.title}</p>
          <p className={styles.text}>
            {info.text} {errorMessage}
          </p>
        </div>
        {info.canRetry && <Button onClick={retry}>Try again</Button>}
      </div>
    </section>
  );
}
