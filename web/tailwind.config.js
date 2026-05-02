/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "#6C5CE7",
          hover: "#5B4BC4",
          soft: "#A29BFE",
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
