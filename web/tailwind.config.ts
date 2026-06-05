import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{js,ts,jsx,tsx}", "./components/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        tracer: {
          bg: "#0a0e17",
          panel: "#111827",
          border: "#1f2937",
          accent: "#38bdf8",
          warn: "#fbbf24",
          danger: "#ef4444",
          ok: "#22c55e",
        },
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
