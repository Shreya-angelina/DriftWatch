import { CheckCheck, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Chip } from '@/components/ui/Chip'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { useSetAlertStatus } from '@/hooks/useMonitoring'
import { formatNum, timeAgo } from '@/lib/format'
import type { AlertRead } from '@/types/api'

interface AlertListProps {
  alerts: AlertRead[]
  /** Model names by id; when given, each row links to its model. */
  modelNames?: Record<string, string>
}

export function AlertList({ alerts, modelNames }: AlertListProps) {
  const mutation = useSetAlertStatus()
  const busyId = mutation.isPending ? mutation.variables?.id : undefined

  return (
    <ul className="divide-y divide-hairline">
      {alerts.map((alert) => {
        const resolved = alert.status === 'resolved'
        return (
          <li key={alert.id} className="flex flex-wrap items-start gap-x-4 gap-y-3 px-5 py-4">
            <SeverityBadge severity={alert.severity} className="mt-0.5" />
            <div className="min-w-0 flex-1 basis-64">
              <div className="flex flex-wrap items-center gap-2">
                <p className={resolved ? 'text-[13px] text-ink-muted' : 'text-[13px] text-ink'}>{alert.title}</p>
                {alert.status !== 'open' && <Chip>{alert.status}</Chip>}
                {modelNames?.[alert.model_id] && (
                  <Link to={`/models/${alert.model_id}`} className="text-xs text-signal-cyan hover:underline">
                    {modelNames[alert.model_id]}
                  </Link>
                )}
                {modelNames?.[alert.model_id] && alert.status !== 'resolved' && (
                  <Link to={`/models/${alert.model_id}?tab=mitigation`} className="text-xs text-ink-muted hover:text-ink hover:underline">
                    Mitigation →
                  </Link>
                )}
              </div>
              <p className="mt-1 text-xs leading-5 text-ink-muted">{alert.message}</p>
              {alert.context.top_features && alert.context.top_features.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {alert.context.top_features.slice(0, 4).map((f) => (
                    <Chip key={f.column}>
                      {f.column} <span className="ml-1 text-ink">{formatNum(f.psi, 2)}</span>
                    </Chip>
                  ))}
                </div>
              )}
              {alert.observed_value != null && alert.threshold != null && (
                <p className="sr-only">
                  Observed {alert.observed_value}, threshold {alert.threshold}
                </p>
              )}
            </div>
            <div className="flex items-center gap-3">
              <span className="font-mono text-2xs text-ink-faint">{timeAgo(alert.created_at)}</span>
              {alert.status === 'open' && (
                <Button disabled={busyId === alert.id} onClick={() => mutation.mutate({ id: alert.id, status: 'acknowledged' })}>
                  Acknowledge
                </Button>
              )}
              {alert.status !== 'resolved' && (
                <Button disabled={busyId === alert.id} onClick={() => mutation.mutate({ id: alert.id, status: 'resolved' })}>
                  <CheckCheck className="h-3 w-3" aria-hidden />
                  Resolve
                </Button>
              )}
              {resolved && (
                <Button disabled={busyId === alert.id} onClick={() => mutation.mutate({ id: alert.id, status: 'open' })}>
                  <RotateCcw className="h-3 w-3" aria-hidden />
                  Reopen
                </Button>
              )}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
