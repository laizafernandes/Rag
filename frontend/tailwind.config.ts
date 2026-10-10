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
        // Marca
        "brand-navy": "#0E2230",
        "brand-navy-700": "#1B3A4B",
        "brand-red": "#B5343C",
        "brand-red-hover": "#9A2B32",

        // Neutros
        background: "#FAF9F7",
        surface: "#FFFFFF",
        border: "#E4E1DC",
        "text-primary": "#14212B",
        "text-secondary": "#5B6670",
        "text-muted": "#8A939B",
        "tag-bg": "#EEF0F1",

        // Semânticas
        success: "#2F6B4F",
        warning: "#A86A1F",

        // Aliases para compatibilidade estrita com os novos tokens
        katalisis: {
          navy: "#0E2230",
          "navy-700": "#1B3A4B",
          red: "#B5343C",
          "red-hover": "#9A2B32",
          surface: "#FFFFFF",
          line: "#E4E1DC",
        },
        brand: {
          50: "#EEF0F1",
          100: "#EEF0F1",
          200: "#E4E1DC",
          300: "#8A939B",
          400: "#5B6670",
          500: "#1B3A4B",
          600: "#1B3A4B",
          700: "#0E2230",
          800: "#0E2230",
          900: "#0E2230",
        },
      },
      fontFamily: {
        sans: ["Montserrat", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
        heading: ["Montserrat", "Segoe UI", "system-ui", "-apple-system", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
