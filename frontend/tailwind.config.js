/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        critical: '#ef4444',
        high: '#f97316',
        medium: '#eab308',
        low: '#3b82f6',
        info: '#22c55e',
        sidebar: {
          bg: '#0f172a',
          active: '#1e40af',
        },
      },
    },
  },
  plugins: [],
};
