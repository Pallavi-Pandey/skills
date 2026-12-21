/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: { extend: {
    colors: { ink: "#0b1020", panel: "#121a2e", line: "#26324b", mint: "#55e6c1", violet: "#a78bfa" },
    boxShadow: { glow: "0 0 35px rgba(85,230,193,.12)" }
  }},
  plugins: []
};
