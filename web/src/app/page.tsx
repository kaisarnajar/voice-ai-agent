import { ConversationPanel } from "@/components/ConversationPanel";
import { VoiceStage } from "@/components/VoiceStage";
import styles from "./page.module.css";

export default function Home() {
  return (
    <main className={styles.page}>
      <VoiceStage />
      <ConversationPanel />
    </main>
  );
}
