import type { NextConfig } from "next";

const config: NextConfig = {
  devIndicators: false,
  // Do not generate AGENTS.md.
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default config;
