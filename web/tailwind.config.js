/** @type {import('tailwindcss').Config} */
/** Tokens aligned with web/DESIGN.md warm-editorial spec. Copernicus/Styrene unavailable → Cormorant Garamond + Inter. */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        /** Canvas floor — DESIGN `{colors.canvas}` (neutral ivory, pairs with olive–bronze primary) */
        cream: "#f8f7f4",
        canvas: "#f8f7f4",
        /** Primary ink — DESIGN `{colors.ink}` */
        charcoal: "#141413",
        ink: "#141413",
        /** Hairlines: same RGB channel as `surface.border` → light=cream, dark=warm gold (no stray “white” rims). */
        hairline: "rgb(var(--color-surface-border-channel) / <alpha-value>)",
        warmBorder: "rgb(var(--color-surface-border-channel) / <alpha-value>)",
        caption: "#6c6a64",
        mutedSoft: "#8e8b82",
        body: "#3d3d3a",
        surfaceCard: "#ede8df",
        surfaceSoft: "#f3f1ec",
        creamStrong: "#e6dfd6",
        /** Primary copy on dark UI — warm gold-beige (literal rgb so color never “falls through” to browser defaults). */
        onDark: "rgb(240 232 210 / <alpha-value>)",
        /** Headings / emphasis on dark — brighter gold. */
        goldNight: {
          bright: "rgb(247 240 218 / <alpha-value>)",
          muted: "rgb(198 186 138 / <alpha-value>)",
        },
        /** Olive–bronze primary (moss + antique brass) — DESIGN `{colors.primary}` */
        brand: {
          DEFAULT: "#786b3e",
          hover: "#5e522f",
          disabled: "#e4ddd6",
          soft: "rgba(120, 107, 62, 0.15)",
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
          border: "rgb(var(--color-surface-border-channel) / <alpha-value>)",
          highlight: "#3d3835",
        },
        accentTeal: "#627a62",
        accentAmber: "#c4a85c",
        surface: {
          card: "#ede8df",
          border: "rgb(var(--color-surface-border-channel) / <alpha-value>)",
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
