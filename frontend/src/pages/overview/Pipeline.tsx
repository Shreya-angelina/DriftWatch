import { Check } from 'lucide-react'

import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Skeleton } from '@/components/ui/Skeleton'
import { useOverview } from '@/hooks/useSystem'
import { cn } from '@/lib/cn'
import type { OverviewSummary } from '@/types/api'

interface Step {
  title: string
  detail: string
  done: (s: OverviewSummary) => boolean
}

const STEPS: Step[] = [
  { title: 'Register a model', detail: 'Declare its task, prediction and label columns.', done: (s) => s.models > 0 },
  { title: 'Upload a reference dataset', detail: 'The known-good data the model was trained or validated on.', done: (s) => s.reference_datasets > 0 },
  { title: 'Create a baseline', detail: 'Freeze per-feature distributions to compare against.', done: (s) => s.baselines > 0 },
  { title: 'Monitor a production batch', detail: 'PSI and KS drift, prediction drift, labelled performance.', done: (s) => s.batches > 0 },
]

export function Pipeline() {
  const { data, isPending } = useOverview()
  const firstOpen = data ? STEPS.findIndex((s) => !s.done(data)) : -1

  return (
    <Card>
      <CardHeader
        title="Monitoring pipeline"
        description="Progress is derived from what exists in the database."
      />
      <CardBody>
        {isPending ? (
          <div className="space-y-4">
            {STEPS.map((s) => (
              <Skeleton key={s.title} className="h-9 w-full" />
            ))}
          </div>
        ) : (
          <ol className="relative space-y-5">
            <span aria-hidden className="absolute bottom-3 left-[11px] top-3 w-px bg-hairline" />
            {STEPS.map((step, index) => {
              const done = data ? step.done(data) : false
              const current = index === firstOpen
              return (
                <li key={step.title} className="relative flex items-start gap-3.5">
                  <span
                    className={cn(
                      'z-10 mt-px flex h-[23px] w-[23px] shrink-0 items-center justify-center rounded-full border bg-white font-mono text-2xs shadow-sm',
                      done && 'border-signal-emerald/35 bg-emerald-50 text-signal-emerald',
                      current && 'border-signal-cyan/40 bg-pastel-periwinkle/60 text-signal-cyan',
                      !done && !current && 'border-hairline text-ink-faint',
                    )}
                  >
                    {done ? <Check className="h-3 w-3" aria-hidden /> : index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <p className={cn('text-[13px]', done ? 'text-ink' : 'text-ink-muted')}>
                        {step.title}
                      </p>
                    </div>
                    <p className="mt-0.5 text-xs text-ink-faint">{step.detail}</p>
                  </div>
                </li>
              )
            })}
          </ol>
        )}
      </CardBody>
    </Card>
  )
}
