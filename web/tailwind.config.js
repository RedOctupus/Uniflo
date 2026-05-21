/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#24368f",
          hover: "#1d2ca7",
          disabled: "#d9dee8",
          soft: "rgba(36, 54, 143, 0.14)",
        },
        cream: "#f8eee7",
        canvas: "#f8eee7",
        charcoal: "#14134c",
        caption: "#69627e",
        mutedSoft: "#807796",
        body: "#202052",
        surfaceCard: "#f7eee9",
        surfaceSoft: "#fbf5f1",
        creamStrong: "#efe4dc",
        warmBorder: "#d9dee8",
        hairline: "#d9dee8",
        onDark: "rgb(240 232 210 / <alpha-value>)",
        goldNight: {
          bright: "rgb(247 240 218 / <alpha-value>)",
          muted: "rgb(198 186 138 / <alpha-value>)",
        },
        night: {
          DEFAULT: "#000000",
          elevated: "#2a2624",
          soft: "#141211",
          border: "#34302c",
          highlight: "#3d3835",
        },
        surface: {
          card: "#f7eee9",
          border: "#d9dee8",
        },
        ink: {
          DEFAULT: "#14134c",
          muted: "#69627e",
        },
        success: "#00B894",
        warn: "#FDCB6E",
        danger: "#D63031",
      },
      borderRadius: {
        xs: "4px",
        btn: "8px",
        card: "12px",
        panel: "16px",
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
      },
      boxShadow: {
        card: "0 18px 48px rgba(80, 62, 104, 0.10)",
        lift: "0 12px 28px rgba(108, 92, 231, 0.18)",
      },
    },
  },
  plugins: [],
};
