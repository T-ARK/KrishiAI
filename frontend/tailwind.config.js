/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'Manrope', 'system-ui', 'sans-serif'],
        display: ['Manrope', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        bento: '0 1px 3px rgba(15, 23, 42, 0.08), 0 8px 24px -8px rgba(15, 23, 42, 0.09)',
        'bento-hover': '0 6px 14px rgba(15, 23, 42, 0.1), 0 18px 36px -12px rgba(22, 101, 52, 0.16)',
      },
      keyframes: {
        rainbow: {
          '0%': { 'background-position': '0%' },
          '100%': { 'background-position': '200%' },
        },
      },
      animation: {
        rainbow: 'rainbow 2s infinite linear',
      },
    },
  },
  plugins: [],
}
