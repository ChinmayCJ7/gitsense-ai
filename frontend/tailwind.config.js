/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0d1117",
        surface: "#161b22",
        border: "#30363d",
        accent: {
          DEFAULT: "#58a6ff",
          purple: "#a371f7",
          green: "#3fb950",
        },
        risk: {
          low: "#3fb950",
          medium: "#d29922",
          high: "#db6d28",
          critical: "#f85149",
        },
      },
      backgroundImage: {
        "gradient-accent": "linear-gradient(135deg, #58a6ff 0%, #a371f7 100%)",
      },
    },
  },
  plugins: [],
};
