import { ArrowUpRight, ShieldCheck } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Skeleton } from '@/components/ui/Skeleton'
import { UrgencyChip } from '@/components/ui/UrgencyChip'
import { useAttention } from '@/hooks/useMonitoring'

/** Models whose latest batch calls for action, most urgent first. Links straight to Mitigation. */
export function AttentionPanel({ limit = 4, title = 'Needs attention' }: { limit?: number; title?: string }) {
  const { data, isPending, isError } = useAttention()
  if (isError) return null
  if (isPending) return <Skeleton className="mb-6 h-24 w-full rounded-2xl" />

  const urgent = data.filter((i) => i.urgency === 'now' || i.urgency === 'schedule')
  if (urgent.length === 0) {
    if (data.length === 0) return null
    return (
      <div className="dw-card mb-6 flex items-center gap-3 px-5 py-3.5 text-xs text-ink-muted">
        <ShieldCheck className="h-4 w-4 text-signal-emerald" aria-hidden />
        No model needs action right now.
      </div>
    )
  }

  return (
    <section aria-label={title} className="dw-card mb-6 p-5">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="font-mono text-2xs uppercase tracking-[0.16em] text-ink-muted">{title}</h3>
        <span className="text-2xs text-ink-faint">
          {urgent.length} of {data.length} models
        </span>
      </div>
      <ul className="divide-y divide-black/[0.06]">
        {urgent.slice(0, limit).map((i) => (
          <li key={i.model_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-2.5">
            <span className="min-w-[9rem] text-[13px] text-ink">{i.name}</span>
            <UrgencyChip urgency={i.urgency} />
            <span className="min-w-0 flex-1 truncate text-xs text-ink-muted">{i.top_action ?? i.headline}</span>
            <Link
              to={`/models/${i.model_id}?tab=mitigation`}
              className="inline-flex h-8 items-center gap-1 rounded-full border border-hairline bg-white/70 px-3 text-xs text-ink-muted transition-colors hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan"
            >
              Open mitigation <ArrowUpRight className="h-3 w-3" aria-hidden />
            </Link>
          </li>
        ))}
      </ul>
      {urgent.length > limit && <p className="mt-2 text-2xs text-ink-faint">+{urgent.length - limit} more in the model list.</p>}
    </section>
  )
}
