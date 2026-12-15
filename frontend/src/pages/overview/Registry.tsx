import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { Skeleton } from '@/components/ui/Skeleton'
import { useOverview } from '@/hooks/useSystem'
import { cn } from '@/lib/cn'
import { formatInt, timeAgo } from '@/lib/format'
import { toneStyles, type Tone } from '@/lib/tone'

interface RowProps {
  label: string
  value: number | string
  tone?: Tone
}

function Row({ label, value, tone = 'neutral' }: RowProps) {
  return (
    <div className="flex items-center justify-between py-2.5">
      <dt className="text-[13px] text-ink-muted">{label}</dt>
      <dd
        className={cn(
          'dw-metric text-[15px]',
          tone === 'neutral' ? 'text-ink' : toneStyles[tone].text,
        )}
      >
        {typeof value === 'number' ? formatInt(value) : value}
      </dd>
    </div>
  )
}

export function Registry() {
  const { data, isPending, isError, error, refetch } = useOverview()

  return (
    <Card>
      <CardHeader title="Registry" description="Everything DriftWatch is tracking." />
      {isError ? (
        <ErrorState
          title="Registry unavailable"
          message={error instanceof Error ? error.message : 'Unable to load registry counts.'}
          onRetry={() => void refetch()}
        />
      ) : (
        <CardBody className="pt-2">
          {isPending ? (
            <div className="space-y-3 pt-3">
              {Array.from({ length: 6 }, (_, i) => (
                <Skeleton key={i} className="h-5 w-full" />
              ))}
            </div>
          ) : (
            <dl className="divide-y divide-hairline">
              <Row label="Models" value={data.models} />
              <Row label="Reference datasets" value={data.reference_datasets} />
              <Row label="Baselines" value={data.baselines} />
              <Row label="Batches analysed" value={data.batches} />
              <Row
                label="Open alerts"
                value={data.open_alerts}
                tone={data.critical_alerts > 0 ? 'crimson' : data.open_alerts > 0 ? 'amber' : 'neutral'}
              />
              <Row label="Last batch" value={timeAgo(data.last_batch_at)} />
            </dl>
          )}
        </CardBody>
      )}
    </Card>
  )
}
