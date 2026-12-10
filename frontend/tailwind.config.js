/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: "#204835",
        "brand-dark": "#183728",
        "brand-canvas": "#f3f7f4",
        "brand-soft": "#e8f0eb",
        "brand-border": "#dce7e0",
        "brand-ink": "#17261e",
        "brand-muted": "#476053",
      },
      fontFamily: {
        headline: ['"Plus Jakarta Sans"', "system-ui", "sans-serif"],
        body: ['"Inter"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
