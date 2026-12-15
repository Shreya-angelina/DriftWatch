/** Telemetry accents encode state only. Full class names so Tailwind can see them. */
export type Tone = 'neutral' | 'cyan' | 'emerald' | 'amber' | 'crimson'

export const toneStyles: Record<Tone, { text: string; dot: string; ring: string; border: string }> = {
  neutral: {
    text: 'text-ink-muted',
    dot: 'bg-ink-faint',
    ring: 'shadow-[0_0_0_3px_rgba(139,139,151,0.18)]',
    border: 'border-hairline',
  },
  cyan: {
    text: 'text-signal-cyan',
    dot: 'bg-signal-cyan',
    ring: 'shadow-[0_0_0_3px_rgba(79,70,229,0.16)]',
    border: 'border-signal-cyan/25',
  },
  emerald: {
    text: 'text-signal-emerald',
    dot: 'bg-signal-emerald',
    ring: 'shadow-[0_0_0_3px_rgba(5,150,105,0.16)]',
    border: 'border-signal-emerald/25',
  },
  amber: {
    text: 'text-signal-amber',
    dot: 'bg-signal-amber',
    ring: 'shadow-[0_0_0_3px_rgba(217,119,6,0.16)]',
    border: 'border-signal-amber/25',
  },
  crimson: {
    text: 'text-signal-crimson',
    dot: 'bg-signal-crimson',
    ring: 'shadow-[0_0_0_3px_rgba(225,29,72,0.16)]',
    border: 'border-signal-crimson/25',
  },
}
