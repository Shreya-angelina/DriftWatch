import { cn } from '@/lib/cn'
import { toneStyles, type Tone } from '@/lib/tone'

export function StatusDot({ tone, className }: { tone: Tone; className?: string }) {
  const style = toneStyles[tone]
  return (
    <span
      aria-hidden
      className={cn('inline-block h-1.5 w-1.5 rounded-full', style.dot, style.ring, className)}
    />
  )
}

interface StatusPillProps {
  tone: Tone
  children: React.ReactNode
  className?: string
}

export function StatusPill({ tone, children, className }: StatusPillProps) {
  const style = toneStyles[tone]
  return (
    <span
      className={cn(
        'inline-flex items-center gap-2 rounded-full border bg-white/[0.02] px-2.5 py-1 font-mono text-2xs',
        style.border,
        style.text,
        className,
      )}
    >
      <StatusDot tone={tone} />
      {children}
    </span>
  )
}
