import { useEffect, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useCreateBaseline } from '@/hooks/useMonitoring'
import type { DatasetRead } from '@/types/api'

import { describeApiError, DialogShell, fieldInputClass, FormField } from './DialogShell'

export function CreateBaselineDialog({
  modelId,
  datasets,
  initialDatasetId,
  open,
  onClose,
}: {
  modelId: string
  datasets: DatasetRead[]
  initialDatasetId?: string
  open: boolean
  onClose: () => void
}) {
  const create = useCreateBaseline(modelId)
  const [datasetId, setDatasetId] = useState(initialDatasetId ?? datasets[0]?.id ?? '')
  const [name, setName] = useState('')
  const [activate, setActivate] = useState(true)

  useEffect(() => {
    if (open) {
      setDatasetId(initialDatasetId ?? datasets[0]?.id ?? '')
    }
  }, [open, initialDatasetId, datasets])

  function resetAndClose() {
    setName('')
    setActivate(true)
    create.reset()
    onClose()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!datasetId) return
    create.mutate(
      { dataset_id: datasetId, name: name.trim() || undefined, activate },
      { onSuccess: resetAndClose },
    )
  }

  return (
    <DialogShell
      open={open}
      onClose={resetAndClose}
      title="Create baseline"
      description="Freeze a feature and performance profile from an uploaded reference dataset."
      onSubmit={submit}
    >
      <div className="mt-5 space-y-4">
        <FormField label="Reference dataset">
          <select
            value={datasetId}
            onChange={(e) => setDatasetId(e.target.value)}
            required
            className={fieldInputClass}
          >
            {datasets.length === 0 ? (
              <option value="">No reference datasets uploaded yet</option>
            ) : (
              datasets.map((d) => (
                <option key={d.id} value={d.id} className="bg-white text-ink">
                  {d.filename} ({d.row_count.toLocaleString()} rows)
                </option>
              ))
            )}
          </select>
        </FormField>

        <FormField label="Baseline name" hint="Optional. Defaults to Baseline vN.">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={120}
            className={fieldInputClass}
            placeholder="Q4 reference baseline"
          />
        </FormField>

        <label className="flex items-center gap-2.5 text-xs text-ink">
          <input
            type="checkbox"
            checked={activate}
            onChange={(e) => setActivate(e.target.checked)}
            className="rounded border-hairline bg-transparent accent-signal-cyan"
          />
          Activate immediately for new production batches
        </label>
      </div>

      {create.isError && (
        <p role="alert" className="mt-4 text-xs text-signal-crimson">
          {describeApiError(create.error)}
        </p>
      )}

      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={resetAndClose}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!datasetId || create.isPending}>
          {create.isPending ? 'Creating…' : 'Create baseline'}
        </Button>
      </div>
    </DialogShell>
  )
}
