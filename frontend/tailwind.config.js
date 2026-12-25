/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ott: {
          bg: '#050914',
          secondary: '#080F20',
          nav: '#0B1428',
          card: '#101D35',
          elevated: '#17294A',
          border: '#263754',
          muted: '#A8B5CC',
        },
        brand: {
          DEFAULT: '#1769FF',
          accent: '#3B82F6',
          light: '#60A5FA',
        },
        live: '#EF4444',
        wicket: '#F43F5E',
        accent: {
          yellow: '#FACC15',
          sky: '#60A5FA',
          danger: '#EF4444',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
        display: ['"Barlow Condensed"', 'Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
