/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#786b3e",
          hover: "#5e522f",
          disabled: "#e4ddd6",
          soft: "rgba(120, 107, 62, 0.15)",
        },
        cream: "#f8f7f4",
        canvas: "#f8f7f4",
        charcoal: "#141413",
        caption: "#6c6a64",
        mutedSoft: "#8e8b82",
        body: "#3d3d3a",
        surfaceCard: "#ede8df",
        surfaceSoft: "#f3f1ec",
        creamStrong: "#e6dfd6",
        warmBorder: "#e4ddd6",
        hairline: "#e4ddd6",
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
          card: "#F8F9FA",
          border: "#E9ECEF",
        },
        ink: {
          DEFAULT: "#1A1A2E",
          muted: "#666666",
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
        card: "0 8px 24px rgba(26, 26, 46, 0.06)",
        lift: "0 12px 28px rgba(108, 92, 231, 0.18)",
      },
    },
  },
  plugins: [],
};
