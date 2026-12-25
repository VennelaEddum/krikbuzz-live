/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#0B1220',
          900: '#121C2D',
          800: '#182438',
          700: '#1F2F49',
        },
        brand: {
          DEFAULT: '#00D084',
          dark: '#00A86B',
        },
        accent: {
          yellow: '#FACC15',
          danger: '#EF4444',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
