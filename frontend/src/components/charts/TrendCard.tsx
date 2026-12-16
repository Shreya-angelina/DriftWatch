import { useState } from 'react'

import { ChartCard } from '@/components/ui/ChartCard'
import { Segmented } from '@/components/ui/Segmented'
import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import type { HistoryPoint, TaskType } from '@/types/api'

import { DriftTimeline } from './DriftTimeline'
import { PERFORMANCE_KEYS, PRIMARY_METRIC, PerformanceTrend } from './PerformanceTrend'

interface Props {
  points: HistoryPoint[]
  task: TaskType
  selectedId?: string
  onSelect: (batchId: string) => void
  loading?: boolean
  hasTarget?: boolean
  /** Wraps each chart (the home page re-draws lines every time the section scrolls into view). */
  wrap?: (chart: React.ReactNode) => React.ReactNode
}

/** One chart at a time: drift or performance. The other numbers stay in tooltips and the table view. */
export function TrendCard({ points, task, selectedId, onSelect, loading, hasTarget = true, wrap = (c) => c }: Props) {
  const [view, setView] = useState<'drift' | 'performance'>('drift')
  const keys = PERFORMANCE_KEYS[task]
  const primary = keys.find((k) => k.key === PRIMARY_METRIC[task])!
  const hasPerf = points.some((p) => keys.some((k) => p.metrics[k.key] != null))

  const toggle = (
    <Segmented
      label="Chart"
      value={view}
      onChange={setView}
      options={[
        { value: 'drift', label: 'Drift' },
        { value: 'performance', label: 'Performance' },
      ]}
    />
  )

  return (
    <ChartCard
      title={view === 'drift' ? 'Drift over time' : 'Performance over time'}
      description={
        view === 'drift'
          ? 'Highest feature PSI per batch; hover for the mean. Click a point to inspect that batch.'
          : `${primary.label} from ground-truth labels; hover for the other metrics.`
      }
      legend={view === 'drift' ? [{ label: 'Max PSI', color: VIZ.accent }] : [{ label: primary.label, color: primary.color }]}
      table={
        view === 'drift'
          ? {
              columns: ['Batch', 'Max PSI', 'Mean PSI', 'Health'],
              rows: points.map((p) => [p.name, formatNum(p.max_psi), formatNum(p.drift_score), p.health ?? '—']),
            }
          : {
              columns: ['Batch', ...keys.map((k) => k.label)],
              rows: points.map((p) => [p.name, ...keys.map((k) => formatNum(p.metrics[k.key]))]),
            }
      }
      loading={loading}
    >
      <div className="mb-3 px-1">{toggle}</div>
      {view === 'drift' ? (
        wrap(<DriftTimeline points={points} selectedId={selectedId} warning={0.1} critical={0.25} onSelect={onSelect} />)
      ) : hasPerf ? (
        wrap(<PerformanceTrend points={points} task={task} />)
      ) : (
        <p className="px-4 py-16 text-center text-xs text-ink-muted">
          No ground-truth labels in these batches{hasTarget ? '' : ' (this model has no target column)'}.
        </p>
      )}
    </ChartCard>
  )
}
