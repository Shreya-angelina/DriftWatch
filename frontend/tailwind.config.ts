import type { Config } from 'tailwindcss'

export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        obsidian: '#FAFAFA',
        graphite: { DEFAULT: '#FFFFFF', raised: '#F4F4F5' },
        hairline: { DEFAULT: '#E6E4DF', strong: '#D4D1CA' },
        ink: { DEFAULT: '#111111', solid: '#111111', muted: '#52525B', faint: '#8B8B97' },
        pastel: {
          lavender: '#EDE9FE',
          periwinkle: '#E0E7FF',
          peach: '#FFEDD5',
          sky: '#E0F2FE',
        },
        signal: {
          cyan: '#4F46E5',
          emerald: '#059669',
          amber: '#D97706',
          crimson: '#E11D48',
          violet: '#7C3AED',
        },
        viz: { current: '#4F46E5', accent: '#8B5CF6', reference: '#94A3B8' },
      },
      fontFamily: {
        sans: ['"Inter Variable"', 'Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono Variable"', '"JetBrains Mono"', 'ui-monospace', 'monospace'],
      },
      letterSpacing: { hero: '-0.055em', display: '-0.035em', tightish: '-0.014em' },
      fontSize: { '2xs': ['11px', '16px'] },
      boxShadow: {
        glass: '0 10px 30px -12px rgba(24, 24, 27, 0.08), 0 1px 2px rgba(24, 24, 27, 0.04)',
        'glass-lg': '0 20px 50px -18px rgba(24, 24, 27, 0.12), 0 2px 6px rgba(24, 24, 27, 0.04)',
      },
    },
  },
  plugins: [],
} satisfies Config
