import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque } from "next/font/google";
import type { ReactNode } from "react";
import "./globals.css";

const font = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font" });

export const metadata: Metadata = {
  title: "Voice AI Agent",
  description: "Talk to an AI agent and hear it answer in real time.",
};

export const viewport: Viewport = { themeColor: "#0b3038" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={font.variable}>
      {/* Browser extensions can add attributes to <body>. React should ignore them. */}
      <body suppressHydrationWarning>{children}</body>
    </html>
  );
}
