import { FileText } from 'lucide-react'

import { Card, CardHeader } from '@/components/ui/Card'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { api } from '@/lib/api'
import { cn } from '@/lib/cn'
import { formatInt, formatNum, timeAgo } from '@/lib/format'
import type { BatchRead } from '@/types/api'

interface Props {
  batches: BatchRead[]
  selectedId?: string
  onSelect: (id: string) => void
}

export function BatchList({ batches, selectedId, onSelect }: Props) {
  return (
    <Card>
      <CardHeader title="Batches" description="Select one to inspect its drift." />
      <ul className="mt-3 max-h-[520px] divide-y divide-hairline overflow-auto border-t border-hairline">
        {batches.map((batch) => {
          const selected = batch.id === selectedId
          return (
            <li key={batch.id} className={cn(selected && 'bg-pastel-periwinkle/35')}>
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelect(batch.id)}
                className="flex w-full flex-col gap-2 px-5 py-3 text-left transition-colors hover:bg-graphite-raised/70 focus-visible:outline focus-visible:outline-1 focus-visible:-outline-offset-1 focus-visible:outline-signal-cyan"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="truncate text-[13px] text-ink">{batch.name}</span>
                  <SeverityBadge severity={batch.health ?? batch.status} />
                </div>
                <div className="flex items-center justify-between font-mono text-2xs text-ink-faint">
                  <span>
                    {formatInt(batch.row_count)} rows · PSI {formatNum(batch.drift_score)}
                  </span>
                  <span>{timeAgo(batch.created_at)}</span>
                </div>
                {batch.status === 'failed' && batch.error_message && (
                  <p role="alert" className="text-xs text-signal-crimson">
                    {batch.error_message}
                  </p>
                )}
              </button>
              {selected && batch.has_report && (
                <a
                  href={api.reportUrl(batch.id)}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 px-5 pb-3 text-xs text-signal-cyan hover:underline"
                >
                  <FileText className="h-3 w-3" aria-hidden />
                  Evidently report
                </a>
              )}
            </li>
          )
        })}
      </ul>
    </Card>
  )
}
