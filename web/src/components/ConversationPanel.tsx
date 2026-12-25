import styles from "./ConversationPanel.module.css";

export function ConversationPanel() {
  return (
    <section className={styles.panel} aria-labelledby="conversation">
      <h2 id="conversation" className={styles.heading}>
        Conversation
      </h2>
      <p className={styles.empty}>
        What you say and what the agent answers will appear here.
      </p>
    </section>
  );
}
