/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        ink: "var(--bg-ink)",
        surface: "var(--bg-surface)",
        raised: "var(--bg-raised)",
        hairline: "var(--border-hairline)",
        txt: "var(--text-primary)",
        muted: "var(--text-muted)",
        risk: {
          critical: "#FF5D73",
          high: "#FF9F43",
          medium: "#F5B942",
          low: "#2DD4BF",
          overstock: "#8B7CFF",
        },
        ai: "#7C9BFF",
      },
      fontFamily: {
        sans: ['"Space Grotesk"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
