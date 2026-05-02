import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#f0fdf4",
          500: "#22c55e",
          600: "#16a34a",
          900: "#14532d",
        },
        score: {
          critical: "#ef4444",
          underprotected: "#f97316",
          partial: "#eab308",
          well: "#22c55e",
          optimized: "#a855f7",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
      },
      animation: {
        "score-fill": "scoreFill 2s ease-out forwards",
        "fade-up": "fadeUp 0.5s ease-out forwards",
        "pulse-glow": "pulseGlow 2s ease-in-out infinite",
      },
      keyframes: {
        scoreFill: {
          "0%": { strokeDashoffset: "565" },
          "100%": { strokeDashoffset: "var(--target-offset)" },
        },
        fadeUp: {
          "0%": { opacity: "0", transform: "translateY(16px)" },
          "100%": { opacity: "1", transform: "translateY(0)" },
        },
        pulseGlow: {
          "0%, 100%": { boxShadow: "0 0 0 0 rgba(34,197,94,0.4)" },
          "50%": { boxShadow: "0 0 0 16px rgba(34,197,94,0)" },
        },
      },
    },
  },
  plugins: [],
};
export default config;
