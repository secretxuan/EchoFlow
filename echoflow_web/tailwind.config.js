/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        // 背景色
        'base': '#0F1115',
        'surface': '#1C1E26',
        'surface-hover': '#252836',
        // 主色调
        'primary': {
          DEFAULT: '#6366F1',
          hover: '#7C7FF7',
          glow: 'rgba(99, 102, 241, 0.4)',
        },
        // 功能色
        'danger': '#EF4444',
        'success': '#10B981',
        'warning': '#F59E0B',
        // 文字色
        'text': {
          primary: 'rgba(255, 255, 255, 0.95)',
          secondary: '#9CA3AF',
          muted: 'rgba(255, 255, 255, 0.5)',
        },
      },
      fontFamily: {
        sans: ['Inter', 'SF Pro Display', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        '2xl': '16px',
        '3xl': '24px',
      },
      backdropBlur: {
        'glass': '20px',
      },
      boxShadow: {
        'glow': '0 0 20px rgba(99, 102, 241, 0.4)',
        'glow-lg': '0 0 40px rgba(99, 102, 241, 0.3)',
      },
      animation: {
        'fade-in': 'fadeIn 0.5s ease-out',
        'slide-up': 'slideUp 0.5s ease-out',
        'pulse-slow': 'pulse 3s infinite',
      },
      keyframes: {
        fadeIn: {
          '0%': { opacity: '0' },
          '100%': { opacity: '1' },
        },
        slideUp: {
          '0%': { opacity: '0', transform: 'translateY(20px)' },
          '100%': { opacity: '1', transform: 'translateY(0)' },
        },
      },
    },
  },
  plugins: [],
}

