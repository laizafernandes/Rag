import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        katalisis: {
          navy: "#002735",
          red: "#C42D3F",
          "red-hover": "#A5252F",
          teal: "#005268",
          coral: "#EA7F5E",
          lavender: "#8B8AAA",
          surface: "#F6F6F9",
          surface2: "#EDEDF3",
          line: "#E4E4EC",
        },
        brand: {
          50: "#FBECEE",
          100: "#F7D9DC",
          500: "#C42D3F",
          600: "#C42D3F",
          700: "#A5252F",
          800: "#005268",
          900: "#002735",
        },
      },
      fontFamily: {
        sans: ["Montserrat", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
