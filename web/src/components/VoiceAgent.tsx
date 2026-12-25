"use client"; // this part runs in the browser, because it opens a connection

import { ConversationPanel } from "@/components/ConversationPanel";
import { VoiceStage } from "@/components/VoiceStage";
import { useVoiceAgent } from "@/hooks/useVoiceAgent";

/** Both halves of the page. They share one connection to the server. */
export function VoiceAgent() {
  const voice = useVoiceAgent();

  return (
    <>
      <VoiceStage voice={voice} />
      <ConversationPanel turns={voice.turns} liveText={voice.liveText} />
    </>
  );
}
