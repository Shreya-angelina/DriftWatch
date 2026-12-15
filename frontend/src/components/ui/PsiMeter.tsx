import { cn } from '@/lib/cn'
import { toneStyles, type Tone } from '@/lib/tone'

interface PsiMeterProps {
  value: number | null
  tone: Tone
  warning?: number
  critical?: number
  max?: number
  className?: string
}

/** PSI on a 0..max scale with hairline ticks where warning and critical begin. */
export function PsiMeter({ value, tone, warning = 0.1, critical = 0.25, max = 0.5, className }: PsiMeterProps) {
  const pct = (v: number) => `${Math.min(100, (v / max) * 100)}%`
  return (
    <div
      role="meter"
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value ?? undefined}
      aria-label="PSI"
      className={cn('relative h-1.5 w-full overflow-hidden rounded-full bg-hairline', className)}
    >
      {value != null && (
        <div className={cn('h-full rounded-full', toneStyles[tone].dot)} style={{ width: pct(value) }} />
      )}
      {[warning, critical].map((t) => (
        <span key={t} aria-hidden className="absolute inset-y-0 w-px bg-obsidian" style={{ left: pct(t) }} />
      ))}
    </div>
  )
}
