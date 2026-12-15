import { CheckCircle2, Database, Layers, Plus, Trash2, Upload } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import { Card, CardHeader } from '@/components/ui/Card'
import { Chip } from '@/components/ui/Chip'
import {
  useActivateBaseline,
  useDeleteBaseline,
  useDeleteDataset,
} from '@/hooks/useMonitoring'
import { formatInt, timeAgo } from '@/lib/format'
import type { BaselineRead, DatasetRead } from '@/types/api'

import { describeApiError } from './DialogShell'

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function BaselineDatasetManager({
  modelId,
  datasets,
  baselines,
  onUploadDataset,
  onCreateBaseline,
}: {
  modelId: string
  datasets: DatasetRead[]
  baselines: BaselineRead[]
  onUploadDataset: () => void
  onCreateBaseline: (datasetId?: string) => void
}) {
  const activate = useActivateBaseline(modelId)
  const deleteBaseline = useDeleteBaseline(modelId)
  const deleteDataset = useDeleteDataset(modelId)

  const baselineError = activate.error ?? deleteBaseline.error
  const datasetError = deleteDataset.error

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader
          title="Baselines"
          description="Frozen reference profiles used to evaluate incoming production batches."
          action={
            <Button onClick={() => onCreateBaseline()} disabled={datasets.length === 0}>
              <Plus className="h-3.5 w-3.5" aria-hidden />
              New baseline
            </Button>
          }
        />

        {baselineError && (
          <p role="alert" className="mt-3 text-xs text-signal-crimson">
            {describeApiError(baselineError)}
          </p>
        )}

        {baselines.length === 0 ? (
          <div className="mt-4 flex flex-col items-center justify-center rounded-lg border border-dashed border-hairline px-4 py-8 text-center">
            <Layers className="h-5 w-5 text-ink-faint" aria-hidden />
            <p className="mt-2 text-xs text-ink-muted">
              {datasets.length === 0
                ? 'Upload a reference dataset first to create a baseline.'
                : 'No baselines created yet.'}
            </p>
          </div>
        ) : (
          <ul className="mt-3 divide-y divide-hairline border-t border-hairline">
            {baselines.map((b) => (
              <li key={b.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="truncate text-[13px] font-medium text-ink">{b.name}</span>
                    <Chip>v{b.version}</Chip>
                    {b.is_active && (
                      <span className="inline-flex items-center gap-1 rounded-md border border-signal-cyan/30 bg-signal-cyan/10 px-1.5 py-0.5 text-2xs font-medium text-signal-cyan">
                        <CheckCircle2 className="h-2.5 w-2.5" aria-hidden />
                        Active
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-2xs text-ink-muted">
                    {formatInt(b.row_count)} rows · {b.feature_count} features · {timeAgo(b.created_at)}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-1.5">
                  {!b.is_active && (
                    <Button
                      onClick={() => activate.mutate(b.id)}
                      disabled={activate.isPending}
                    >
                      Activate
                    </Button>
                  )}
                  <button
                    type="button"
                    aria-label={`Delete ${b.name}`}
                    title="Delete baseline"
                    disabled={deleteBaseline.isPending}
                    onClick={() => deleteBaseline.mutate(b.id)}
                    className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-hairline text-ink-muted transition-colors hover:border-signal-crimson/40 hover:text-signal-crimson disabled:opacity-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card>
        <CardHeader
          title="Reference datasets"
          description="Uploaded CSV or Parquet snapshots available for building baselines."
          action={
            <Button onClick={onUploadDataset}>
              <Upload className="h-3.5 w-3.5" aria-hidden />
              Upload dataset
            </Button>
          }
        />

        {datasetError && (
          <p role="alert" className="mt-3 text-xs text-signal-crimson">
            {describeApiError(datasetError)}
          </p>
        )}

        {datasets.length === 0 ? (
          <div className="mt-4 flex flex-col items-center justify-center rounded-lg border border-dashed border-hairline px-4 py-8 text-center">
            <Database className="h-5 w-5 text-ink-faint" aria-hidden />
            <p className="mt-2 text-xs text-ink-muted">No reference datasets uploaded yet.</p>
          </div>
        ) : (
          <ul className="mt-3 divide-y divide-hairline border-t border-hairline">
            {datasets.map((d) => {
              const featureCount = d.columns.filter((c) => c.role === 'feature').length
              return (
                <li key={d.id} className="flex items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-[13px] font-medium text-ink">{d.filename}</p>
                    <p className="mt-1 text-2xs text-ink-muted">
                      {formatInt(d.row_count)} rows · {featureCount} features · {formatBytes(d.size_bytes)} ·{' '}
                      {timeAgo(d.created_at)}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-1.5">
                    <Button onClick={() => onCreateBaseline(d.id)}>Create baseline</Button>
                    <button
                      type="button"
                      aria-label={`Delete ${d.filename}`}
                      title="Delete dataset"
                      disabled={deleteDataset.isPending}
                      onClick={() => deleteDataset.mutate(d.id)}
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-hairline text-ink-muted transition-colors hover:border-signal-crimson/40 hover:text-signal-crimson disabled:opacity-50"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    </button>
                  </div>
                </li>
              )
            })}
          </ul>
        )}
      </Card>
    </div>
  )
}
