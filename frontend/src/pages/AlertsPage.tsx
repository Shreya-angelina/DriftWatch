import { BellOff } from 'lucide-react'
import { useMemo, useState } from 'react'

import { AlertList } from '@/components/alerts/AlertList'
import { Card } from '@/components/ui/Card'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { PageHeader } from '@/components/ui/PageHeader'
import { Segmented } from '@/components/ui/Segmented'
import { Skeleton } from '@/components/ui/Skeleton'
import { useAlerts, useModels } from '@/hooks/useMonitoring'
import type { AlertSeverity, AlertStatus } from '@/types/api'

export default function AlertsPage() {
  const [status, setStatus] = useState<AlertStatus | 'all'>('open')
  const [severity, setSeverity] = useState<AlertSeverity | 'all'>('all')
  const alerts = useAlerts({
    status: status === 'all' ? undefined : status,
    severity: severity === 'all' ? undefined : severity,
  })
  const models = useModels()
  const names = useMemo(
    () => Object.fromEntries((models.data ?? []).map((m) => [m.id, m.name])),
    [models.data],
  )

  return (
    <>
      <PageHeader title="Alerts" description="Threshold rules evaluated after every completed batch." />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Segmented
          label="Status"
          value={status}
          onChange={setStatus}
          options={[
            { value: 'open', label: 'Open' },
            { value: 'acknowledged', label: 'Acknowledged' },
            { value: 'resolved', label: 'Resolved' },
            { value: 'all', label: 'All' },
          ]}
        />
        <Segmented
          label="Severity"
          value={severity}
          onChange={setSeverity}
          options={[
            { value: 'all', label: 'Any severity' },
            { value: 'critical', label: 'Critical' },
            { value: 'warning', label: 'Warning' },
          ]}
        />
      </div>

      <Card>
        {alerts.isError ? (
          <ErrorState
            title="Could not load alerts"
            message={alerts.error instanceof Error ? alerts.error.message : 'Unknown error'}
            onRetry={() => void alerts.refetch()}
          />
        ) : alerts.isPending ? (
          <div className="space-y-4 p-5">
            {Array.from({ length: 3 }, (_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        ) : alerts.data.length === 0 ? (
          <EmptyState icon={BellOff} title="No alerts here">
            Alerts appear when a batch breaks one of a model&apos;s rules, for example a feature PSI above 0.25.
          </EmptyState>
        ) : (
          <AlertList alerts={alerts.data} modelNames={names} />
        )}
      </Card>
    </>
  )
}
