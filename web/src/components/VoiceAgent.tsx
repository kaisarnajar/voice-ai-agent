"use client";

import { ConversationPanel } from "@/components/ConversationPanel";
import { VoiceStage } from "@/components/VoiceStage";
import { useVoiceAgent } from "@/hooks/useVoiceAgent";

export function VoiceAgent() {
  const voice = useVoiceAgent();

  return (
    <>
      <VoiceStage voice={voice} />
      <ConversationPanel
        turns={voice.turns}
        liveText={voice.liveText}
        needsYes={voice.needsYes}
        onAnswer={voice.sendText}
      />
    </>
  );
}
