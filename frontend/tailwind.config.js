/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        dark: {
          bg: '#070C10',
          surface: '#0E1720',
          card: '#14222E',
          border: '#1E3242',
          muted: '#8A9DAE',
        },
        brand: {
          teal: '#0F766E',
          mint: '#10B981',
          accent: '#2DD4BF',
        },
        status: {
          present: '#10B981',   // Mint green
          phone: '#F59E0B',     // Amber
          drowsy: '#EF4444',    // Coral red
          unknown: '#64748B',   // Slate gray
        }
      },
      fontFamily: {
        display: ['Space Grotesk', 'Outfit', 'sans-serif'],
        body: ['Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      }
    },
  },
  plugins: [],
}
