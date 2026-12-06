/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}', './demo/*.{html,tsx}'],
  theme: { extend: {
    fontFamily: { sans: ['-apple-system', 'BlinkMacSystemFont', 'SF Pro Display', 'Segoe UI', 'system-ui', 'sans-serif'] },
    colors: { ink: { 950: '#f6f8fc', 900: '#ffffff', 800: '#f2f6fd', 700: '#e9eef6' }, edge: '#e5eaf2', accent: '#397de0' },
  } },
  plugins: [],
};
