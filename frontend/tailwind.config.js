/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#050b16",
          900: "#091224",
          850: "#0d1a31",
          800: "#11223f",
          700: "#1a3158",
        },
        accent: {
          cyan: "#22d3ee",
          blue: "#38bdf8",
          emerald: "#34d399",
          amber: "#fbbf24",
          orange: "#fb923c",
          rose: "#f87171",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
};
