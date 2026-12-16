import { Inbox, Upload } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { TrendCard } from '@/components/charts/TrendCard'
import { Button } from '@/components/ui/Button'
import { useBaselines, useBatches, useHistory } from '@/hooks/useMonitoring'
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
        <div className="space-y-4">
          <Float speed={0.4}>
            <TrendCard
              points={points}
              task={model.task_type}
              selectedId={selectedId}
              onSelect={setPicked}
              hasTarget={Boolean(model.target_column)}
              wrap={(chart) => <DrawOnView>{chart}</DrawOnView>}
            />
          </Float>
          <Float speed={0.6}>
            <BatchList batches={batches.data ?? []} selectedId={selectedId} onSelect={setPicked} limit={5} />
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
