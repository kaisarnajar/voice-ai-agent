import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque } from "next/font/google";
import type { ReactNode } from "react";
// The order matters: a later file wins over an earlier one.
import "./styles/theme.css";
import "./styles/base.css";
import "./styles/stage.css";
import "./styles/waveform.css";
import "./styles/conversation.css";
import "./styles/timing.css";

const font = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font" });

export const metadata: Metadata = {
  title: "Voice AI Agent",
  description: "Talk to an AI agent and hear it answer in real time.",
};

export const viewport: Viewport = { themeColor: "#0b3038" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      {/* Browser extensions can add attributes to <body>. */}
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}
