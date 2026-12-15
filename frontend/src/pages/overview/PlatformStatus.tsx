import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { ErrorState } from '@/components/ui/ErrorState'
import { Metric } from '@/components/ui/Metric'
import { StatusPill } from '@/components/ui/StatusDot'
import { useHealth } from '@/hooks/useSystem'
import { formatMs } from '@/lib/format'

export function PlatformStatus() {
  const { data, isPending, isError, error, refetch, isFetching } = useHealth()

  const pill = isError ? (
    <StatusPill tone="crimson">unreachable</StatusPill>
  ) : data ? (
    <StatusPill tone={data.status === 'ok' ? 'emerald' : 'amber'}>{data.status}</StatusPill>
  ) : (
    <StatusPill tone="neutral">checking</StatusPill>
  )

  return (
    <Card>
      <CardHeader
        title="Platform status"
        description="Live round-trip from the browser to the API and PostgreSQL."
        action={pill}
      />

      {isError ? (
        <ErrorState
          title="Backend unreachable"
          message={error instanceof Error ? error.message : 'Unknown error'}
          onRetry={() => void refetch()}
        />
      ) : (
        <CardBody>
          <div className="grid grid-cols-2 gap-y-6 md:grid-cols-4 md:divide-x md:divide-hairline">
            <Metric
              label="Database"
              loading={isPending}
              value={data?.database.status ?? '—'}
              tone={data?.database.status === 'up' ? 'emerald' : 'crimson'}
              className="md:pr-5"
            />
            <Metric
              label="Latency"
              loading={isPending}
              value={formatMs(data?.database.latency_ms)}
              unit="ms"
              className="md:px-5"
            />
            <Metric
              label="PostgreSQL"
              loading={isPending}
              value={data?.database.server_version?.split(' ')[0] ?? '—'}
              className="md:px-5"
            />
            <Metric
              label="Schema"
              loading={isPending}
              value={data?.database.schema_ready ? 'ready' : 'pending'}
              tone={data?.database.schema_ready ? 'emerald' : 'amber'}
              hint={data ? `${data.app} ${data.version} · ${data.environment}` : undefined}
              className="md:pl-5"
            />
          </div>
          {isFetching && !isPending && (
            <p className="mt-4 font-mono text-2xs text-ink-faint">refreshing…</p>
          )}
        </CardBody>
      )}
    </Card>
  )
}
