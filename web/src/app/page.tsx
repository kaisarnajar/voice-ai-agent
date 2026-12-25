import { ConversationPanel } from "@/components/ConversationPanel";
import { VoiceStage } from "@/components/VoiceStage";

export default function Home() {
  return (
    <main className="page">
      <VoiceStage />
      <ConversationPanel />
    </main>
  );
}
