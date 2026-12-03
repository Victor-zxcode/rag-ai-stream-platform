/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17211f",
        moss: "#196b55",
        canvas: "#f6f7f9",
        "moss-dark": "#14543f",
        "active-tint": "#edf5f1",
        "highlight-tint": "#dcefe7",
        "on-success-container": "#00382a",
        variant: "#3f4944",
        "outline-variant": "#d5ddd9",
        error: "#ba1a1a",
        "error-container": "#ffdAD6",
        "on-error-container": "#93000a",
      },
      fontFamily: {
        sans: ["Commissioner", "ui-sans-serif", "system-ui", "sans-serif"],
        display: ["Archivo", "sans-serif"],
        body: ["Commissioner", "sans-serif"],
        mono: ["Source Code Pro", "monospace"],
      },
      boxShadow: {
        soft: "0 14px 45px rgba(25, 43, 38, 0.08)",
      },
    },
  },
  plugins: [],
};
