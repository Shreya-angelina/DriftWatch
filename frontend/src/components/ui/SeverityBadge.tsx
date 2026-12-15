import { cn } from '@/lib/cn'
import { SEVERITY, type Severity } from '@/lib/severity'
import { toneStyles } from '@/lib/tone'

export function SeverityBadge({ severity, className }: { severity: Severity; className?: string }) {
  const { label, tone, icon: Icon, spin } = SEVERITY[severity]
  const style = toneStyles[tone]
  return (
    <span
      className={cn(
        'inline-flex h-6 items-center gap-1.5 rounded-full border bg-white/85 px-2.5 text-2xs font-medium shadow-sm',
        style.border,
        style.text,
        className,
      )}
    >
      <Icon className={cn('h-3 w-3', spin && 'animate-spin')} aria-hidden />
      {label}
    </span>
  )
}
