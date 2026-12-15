import { Inbox, Upload } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { DriftTimeline } from '@/components/charts/DriftTimeline'
import { PERFORMANCE_KEYS, PerformanceTrend } from '@/components/charts/PerformanceTrend'
import { Button } from '@/components/ui/Button'
import { ChartCard } from '@/components/ui/ChartCard'
import { useBaselines, useBatches, useHistory } from '@/hooks/useMonitoring'
import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import { BatchList } from '@/pages/model/BatchList'
import { UploadBatchDialog } from '@/pages/model/UploadBatchDialog'

import { DrawOnView } from './DrawOnView'
import { ModelPicker } from './ModelPicker'
import { Float, Section } from './Section'
import type { Focus } from './useFocusModel'

export function HistorySection({ focus }: { focus: Focus }) {
  const { model, list, select } = focus
  const id = model?.id ?? ''
  const history = useHistory(id)
  const batches = useBatches(id)
  const baselines = useBaselines(id)
  const [uploading, setUploading] = useState(false)
  const [picked, setPicked] = useState<string>()
  const points = history.data ?? []
  const keys = model ? PERFORMANCE_KEYS[model.task_type] : PERFORMANCE_KEYS.classification
  const selectedId = picked ?? points.at(-1)?.batch_id

  return (
    <Section
      id="history"
      number="04"
      label="Monitoring History"
      title="Watch it unfold over time."
      lead={model ? `${model.name} — drift and ground-truth performance, batch by batch.` : undefined}
      actions={
        <>
          <ModelPicker models={list} value={model?.id} onChange={select} />
          {model?.active_baseline && (
            <Button variant="primary" className="h-10 px-5" onClick={() => setUploading(true)}>
              <Upload className="h-3.5 w-3.5" aria-hidden />
              Upload batch
            </Button>
          )}
        </>
      }
    >
      {!model || points.length === 0 ? (
        <div className="dw-card flex flex-col items-center gap-3 p-12 text-center">
          <Inbox className="h-6 w-6 text-ink-faint" aria-hidden />
          <p className="max-w-md text-[13px] leading-5 text-ink-muted">
            {history.isPending && model
              ? 'Loading history…'
              : 'History appears after the first completed batch. Upload one to a model that has an active baseline.'}
          </p>
          {model && (
            <Link to={`/models/${model.id}`}>
              <Button>Open workspace</Button>
            </Link>
          )}
        </div>
      ) : (
        <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <Float speed={0.4}>
            <ChartCard
              title="Drift over time"
              description="Mean and maximum PSI per batch."
              legend={[
                { label: 'Mean PSI', color: VIZ.current },
                { label: 'Max PSI', color: VIZ.accent },
              ]}
              table={{
                columns: ['Batch', 'Mean PSI', 'Max PSI', 'Health'],
                rows: points.map((p) => [p.name, formatNum(p.drift_score), formatNum(p.max_psi), p.health ?? '—']),
              }}
            >
              <DrawOnView>
                <DriftTimeline points={points} selectedId={selectedId} warning={0.1} critical={0.25} onSelect={setPicked} />
              </DrawOnView>
            </ChartCard>
          </Float>
          <Float speed={0.9}>
            <ChartCard
              title="Performance"
              description="From ground-truth labels."
              legend={keys.map((k) => ({ label: k.label, color: k.color }))}
              table={{
                columns: ['Batch', ...keys.map((k) => k.label)],
                rows: points.map((p) => [p.name, ...keys.map((k) => formatNum(p.metrics[k.key]))]),
              }}
            >
              <DrawOnView>
                {points.some((p) => keys.some((k) => p.metrics[k.key] != null)) ? (
                  <PerformanceTrend points={points} task={model.task_type} />
                ) : (
                  <p className="px-4 py-16 text-center text-xs text-ink-muted">No ground-truth labels in these batches.</p>
                )}
              </DrawOnView>
            </ChartCard>
          </Float>
          <Float speed={0.6} className="lg:col-span-2">
            <BatchList batches={batches.data ?? []} selectedId={selectedId} onSelect={setPicked} />
          </Float>
        </div>
      )}

      {model && (
        <UploadBatchDialog
          modelId={model.id}
          baselines={baselines.data ?? []}
          open={uploading}
          onClose={() => setUploading(false)}
        />
      )}
    </Section>
  )
}
