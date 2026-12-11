/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        cream: 'var(--bg-primary)',
        ivory: 'var(--bg-surface)',
        beige: 'var(--bg-subtle)',
        forest: 'var(--brand-primary)',
        'forest-hover': 'var(--brand-hover)',
        sage: 'var(--accent-sage)',
        gold: 'var(--accent-gold)',
        earth: 'var(--accent-earth)',
        pastel: 'var(--accent-pastel)',
      },
      fontFamily: {
        serif: ['Georgia', 'Palatino Linotype', 'Book Antiqua', 'Cambria', 'Times New Roman', 'serif'],
        sans: ['system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
