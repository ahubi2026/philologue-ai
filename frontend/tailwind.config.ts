import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          50: "#eef3f8",
          100: "#dce6f1",
          600: "#284d7a",
          700: "#1f3a5f",
          800: "#162a45",
        },
      },
    },
  },
  plugins: [],
};

export default config;
