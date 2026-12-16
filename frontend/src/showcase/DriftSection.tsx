import { Inbox } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Skeleton } from '@/components/ui/Skeleton'
import { useBatch, useBatches, useHistory } from '@/hooks/useMonitoring'
import { FeatureDrift } from '@/pages/model/FeatureDrift'
import { KpiStrip } from '@/pages/model/KpiStrip'

import { Float, Section } from './Section'
import { ModelPicker } from './ModelPicker'
import type { Focus } from './useFocusModel'
import { Link } from 'react-router-dom'

function Empty({ modelId, text }: { modelId?: string; text: string }) {
  return (
    <div className="dw-card flex flex-col items-center gap-3 p-12 text-center">
      <Inbox className="h-6 w-6 text-ink-faint" aria-hidden />
      <p className="max-w-md text-[13px] leading-5 text-ink-muted">{text}</p>
      {modelId && (
        <Link to={`/models/${modelId}`}>
          <Button variant="primary">Open workspace</Button>
        </Link>
      )}
    </div>
  )
}

export function DriftSection({ focus }: { focus: Focus }) {
  const { model, list, select } = focus
  const id = model?.id ?? ''
  const history = useHistory(id)
  const batches = useBatches(id)
  const [picked, setPicked] = useState<{ model: string; batch: string }>()
  const fallback = history.data?.at(-1)?.batch_id ?? batches.data?.[0]?.id
  const batchId = picked?.model === id ? picked.batch : fallback
  const batch = useBatch(batchId)

  return (
    <Section
      id="drift"
      number="03"
      label="Drift Analysis"
      title="See exactly what moved."
      lead={model ? `${model.name} — each feature's PSI and KS result against its frozen baseline.` : undefined}
      actions={
        <>
          <ModelPicker models={list} value={model?.id} onChange={select} />
          {(batches.data?.length ?? 0) > 1 && (
            <select
              aria-label="Batch"
              value={batchId ?? ''}
              onChange={(e) => setPicked({ model: id, batch: e.target.value })}
              className="h-9 rounded-full border border-white/80 bg-white/60 px-3 text-xs text-ink shadow-glass backdrop-blur-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan"
            >
              {batches.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </select>
          )}
        </>
      }
    >
      {!model ? (
        <Empty text="Register a model to start analysing drift." />
      ) : !model.active_baseline || model.batch_count === 0 ? (
        <Empty
          modelId={model.id}
          text={
            !model.active_baseline
              ? 'This model has no active baseline yet. Upload a reference dataset and create one in its workspace.'
              : 'No production batches yet. Upload one from the workspace to see feature drift.'
          }
        />
      ) : (
        <div className="space-y-4">
          <Float speed={0.35}>
            <KpiStrip model={model} batch={batch.data} loading={batch.isPending} compact />
          </Float>
          <Float speed={0.8}>
            {batch.data ? <FeatureDrift batch={batch.data} expandOnClick /> : <Skeleton className="h-[360px] rounded-2xl" />}
          </Float>
        </div>
      )}
    </Section>
  )
}
