"use client";

import { Button } from "@/components/Button";
import { StatusBadge } from "@/components/StatusBadge";
import { Waveform } from "@/components/Waveform";
import { useVoiceSocket } from "@/hooks/useVoiceSocket";
import { describe } from "@/lib/connection";
import styles from "./VoiceStage.module.css";

/** The main area: who we are, the waveform, and what is happening now. */
export function VoiceStage() {
  const { connection, retry } = useVoiceSocket();
  const { title, text, canRetry } = describe(connection);

  return (
    <section className={styles.stage}>
      <header className={styles.header}>
        <h1 className={styles.name}>Voice AI Agent</h1>
        <StatusBadge status={connection.status} />
      </header>

      <Waveform status={connection.status} />

      <div className={styles.message}>
        <div aria-live="polite">
          <p className={styles.title}>{title}</p>
          <p className={styles.text}>{text}</p>
        </div>
        {canRetry && <Button onClick={retry}>Try again</Button>}
      </div>
    </section>
  );
}
