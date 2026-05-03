/** @type {import('tailwindcss').Config} */
/** Tokens aligned with web/DESIGN.md warm-editorial spec. Copernicus/Styrene unavailable → Cormorant Garamond + Inter. */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        /** Canvas floor — DESIGN `{colors.canvas}` */
        cream: "#faf9f5",
        canvas: "#faf9f5",
        /** Primary ink — DESIGN `{colors.ink}` */
        charcoal: "#141413",
        ink: "#141413",
        hairline: "#e6dfd8",
        warmBorder: "#e6dfd8",
        caption: "#6c6a64",
        mutedSoft: "#8e8b82",
        body: "#3d3d3a",
        surfaceCard: "#efe9de",
        surfaceSoft: "#f5f0e8",
        creamStrong: "#e8e0d2",
        /** Primary copy on dark UI — soft grey (reference: ~#E0E0E0, easier on true black than pure white). */
        onDark: "#e0e0e0",
        /** Coral CTA — DESIGN `{colors.primary}` */
        brand: {
          DEFAULT: "#cc785c",
          hover: "#a9583e",
          disabled: "#e6dfd8",
          soft: "rgba(204, 120, 92, 0.15)",
        },
        /**
         * Dark surfaces — true-black canvas; card surfaces use `.panel-night` in index.css
         * (sets background-color + gradient under html.dark).
         * `elevated` stays a flat mid-tone for chips, border accents, and non-gradient fills.
         */
        night: {
          DEFAULT: "#000000",
          elevated: "#2a2624",
          soft: "#141211",
          border: "#403c38",
          highlight: "#3d3835",
        },
        accentTeal: "#5db8a6",
        accentAmber: "#e8a55a",
        surface: {
          card: "#efe9de",
          border: "#e6dfd8",
        },
        inkMuted: "#6c6a64",
        success: "#5db872",
        warn: "#d4a017",
        danger: "#c64545",
      },
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "sans-serif",
        ],
        /** DESIGN display substitute — Cormorant Garamond */
        display: ["Cormorant Garamond", "Georgia", "Times New Roman", "serif"],
      },
      borderRadius: {
        xs: "4px",
        btn: "8px",
        card: "12px",
        panel: "16px",
      },
      boxShadow: {
        /** DESIGN: rare shadow — `0 1px 3px rgba(20,20,19,0.08)` */
        lift: "0 1px 3px rgba(20, 20, 19, 0.08)",
        card: "0 1px 0 rgba(20, 20, 19, 0.04)",
      },
      letterSpacing: {
        display: "-0.045em",
        hero: "-0.035em",
      },
      keyframes: {
        float: {
          "0%, 100%": { transform: "translateY(0)" },
          "50%": { transform: "translateY(-7px)" },
        },
      },
      animation: {
        float: "float 5s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
