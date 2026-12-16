import { AlertTriangle, CheckCircle2, Eye, Scale, type LucideIcon } from 'lucide-react'

import { cn } from '@/lib/cn'
import type { Urgency } from '@/types/api'

export const URGENCY: Record<Urgency, { label: string; icon: LucideIcon; tone: string }> = {
  now: { label: 'Act now', icon: AlertTriangle, tone: 'border-signal-crimson/30 bg-signal-crimson/5 text-signal-crimson' },
  schedule: { label: 'Plan a retrain', icon: Scale, tone: 'border-signal-amber/30 bg-signal-amber/5 text-signal-amber' },
  monitor: { label: 'Keep watching', icon: Eye, tone: 'border-hairline bg-white/60 text-ink-muted' },
  none: { label: 'All clear', icon: CheckCircle2, tone: 'border-signal-emerald/30 bg-signal-emerald/5 text-signal-emerald' },
}

/** Icon + label + colour, never colour alone. */
export function UrgencyChip({ urgency, className }: { urgency: Urgency; className?: string }) {
  const u = URGENCY[urgency]
  return (
    <span className={cn('inline-flex h-6 items-center gap-1.5 rounded-full border px-2.5 text-2xs', u.tone, className)}>
      <u.icon className="h-3 w-3" aria-hidden />
      {u.label}
    </span>
  )
}
