import { useEffect, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useUploadBatch } from '@/hooks/useMonitoring'
import type { BaselineRead } from '@/types/api'

import {
  describeApiError,
  DialogShell,
  fieldInputClass,
  FileDropInput,
  FormField,
} from './DialogShell'

export function UploadBatchDialog({
  modelId,
  baselines,
  open,
  onClose,
  onUploaded,
}: {
  modelId: string
  baselines: BaselineRead[]
  open: boolean
  onClose: () => void
  onUploaded?: (batchId: string) => void
}) {
  const upload = useUploadBatch(modelId)
  const active = baselines.find((b) => b.is_active) ?? baselines[0]
  const [file, setFile] = useState<File | null>(null)
  const [name, setName] = useState('')
  const [baselineId, setBaselineId] = useState(active?.id ?? '')

  useEffect(() => {
    if (open) {
      setBaselineId(active?.id ?? '')
    }
  }, [open, active?.id])

  function resetAndClose() {
    setFile(null)
    setName('')
    upload.reset()
    onClose()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    upload.mutate(
      { file, name: name.trim() || undefined, baselineId: baselineId || undefined },
      {
        onSuccess: (batch) => {
          onUploaded?.(batch.id)
          resetAndClose()
        },
      },
    )
  }

  return (
    <DialogShell
      open={open}
      onClose={resetAndClose}
      title="Upload production batch"
      description="Compare a new inference batch against a baseline to compute drift and performance."
      onSubmit={submit}
    >
      <div className="mt-5 space-y-4">
        <FormField label="Batch file">
          <FileDropInput file={file} onSelect={setFile} placeholder="Select production CSV or Parquet" />
        </FormField>

        <FormField label="Batch name" hint="Optional. Defaults to the uploaded filename.">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={120}
            className={fieldInputClass}
            placeholder="day1_stable"
          />
        </FormField>

        <FormField label="Compare against baseline">
          <select
            value={baselineId}
            onChange={(e) => setBaselineId(e.target.value)}
            className={fieldInputClass}
          >
            {baselines.length === 0 ? (
              <option value="">No baselines available</option>
            ) : (
              baselines.map((b) => (
                <option key={b.id} value={b.id} className="bg-white text-ink">
                  {b.name} (v{b.version}){b.is_active ? ' — Active' : ''}
                </option>
              ))
            )}
          </select>
        </FormField>
      </div>

      {upload.isError && (
        <p role="alert" className="mt-4 text-xs text-signal-crimson">
          {describeApiError(upload.error)}
        </p>
      )}

      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={resetAndClose}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!file || baselines.length === 0 || upload.isPending}>
          {upload.isPending ? 'Uploading…' : 'Upload batch'}
        </Button>
      </div>
    </DialogShell>
  )
}
