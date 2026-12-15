import { BellOff } from 'lucide-react'
import { useMemo, useState } from 'react'

import { AlertList } from '@/components/alerts/AlertList'
import { Segmented } from '@/components/ui/Segmented'
import { Skeleton } from '@/components/ui/Skeleton'
import { useAlerts, useModels } from '@/hooks/useMonitoring'
import type { AlertSeverity, AlertStatus } from '@/types/api'

import { Float, Section } from './Section'

export function AlertsSection() {
  const [status, setStatus] = useState<AlertStatus | 'all'>('open')
  const [severity, setSeverity] = useState<AlertSeverity | 'all'>('all')
  const alerts = useAlerts({
    status: status === 'all' ? undefined : status,
    severity: severity === 'all' ? undefined : severity,
  })
  const models = useModels()
  const names = useMemo(() => Object.fromEntries((models.data ?? []).map((m) => [m.id, m.name])), [models.data])

  return (
    <Section
      id="alerts"
      number="05"
      label="Alerts"
      title="Act before users notice."
      lead="Threshold rules are evaluated after every completed batch. Acknowledge or resolve right here."
      actions={
        <>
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
              { value: 'all', label: 'Any' },
              { value: 'critical', label: 'Critical' },
              { value: 'warning', label: 'Warning' },
            ]}
          />
        </>
      }
    >
      <Float speed={0.5}>
        <div className="dw-card overflow-hidden">
          {alerts.isError ? (
            <p role="alert" className="p-10 text-center text-sm text-signal-crimson">
              {alerts.error instanceof Error ? alerts.error.message : 'Could not load alerts.'}
            </p>
          ) : alerts.isPending ? (
            <div className="space-y-4 p-6">
              {Array.from({ length: 3 }, (_, i) => (
                <Skeleton key={i} className="h-12 w-full" />
              ))}
            </div>
          ) : alerts.data.length === 0 ? (
            <div className="flex flex-col items-center gap-3 p-12 text-center">
              <BellOff className="h-6 w-6 text-ink-faint" aria-hidden />
              <p className="text-[15px] text-ink">All quiet</p>
              <p className="max-w-md text-xs leading-5 text-ink-muted">
                Alerts appear when a batch breaks one of a model&apos;s rules, such as a feature PSI above 0.25.
              </p>
            </div>
          ) : (
            <div className="max-h-[56vh] overflow-y-auto">
              <AlertList alerts={alerts.data} modelNames={names} />
            </div>
          )}
        </div>
      </Float>
    </Section>
  )
}
