import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useCreateBaseline, useUploadDataset } from '@/hooks/useMonitoring'

import {
  describeApiError,
  DialogShell,
  fieldInputClass,
  FileDropInput,
  FormField,
} from './DialogShell'

export function UploadDatasetDialog({
  modelId,
  hasActiveBaseline,
  open,
  onClose,
}: {
  modelId: string
  hasActiveBaseline: boolean
  open: boolean
  onClose: () => void
}) {
  const upload = useUploadDataset(modelId)
  const createBaseline = useCreateBaseline(modelId)
  const [file, setFile] = useState<File | null>(null)
  const [ignoreColumns, setIgnoreColumns] = useState('')
  const [autoBaseline, setAutoBaseline] = useState(!hasActiveBaseline)
  const [baselineName, setBaselineName] = useState('')

  const busy = upload.isPending || createBaseline.isPending
  const error = upload.error ?? createBaseline.error

  function resetAndClose() {
    setFile(null)
    setIgnoreColumns('')
    setBaselineName('')
    upload.reset()
    createBaseline.reset()
    onClose()
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file) return
    try {
      const dataset = await upload.mutateAsync({ file, ignoreColumns })
      if (autoBaseline) {
        await createBaseline.mutateAsync({
          dataset_id: dataset.id,
          name: baselineName.trim() || undefined,
          activate: true,
        })
      }
      resetAndClose()
    } catch {
      /* surfaced by mutation error state */
    }
  }

  return (
    <DialogShell
      open={open}
      onClose={resetAndClose}
      title="Upload reference dataset"
      description="Upload training or reference data used to profile features and build baselines."
      onSubmit={submit}
    >
      <div className="mt-5 space-y-4">
        <FormField label="Reference file">
          <FileDropInput file={file} onSelect={setFile} placeholder="Select reference CSV or Parquet" />
        </FormField>

        <FormField
          label="Ignore columns"
          hint="Optional comma-separated columns to exclude from drift checks (e.g. customer_id)."
        >
          <input
            value={ignoreColumns}
            onChange={(e) => setIgnoreColumns(e.target.value)}
            className={fieldInputClass}
            placeholder="customer_id, session_id"
          />
        </FormField>

        <label className="flex items-start gap-2.5 rounded-xl border border-hairline bg-graphite-raised/60 px-3 py-2.5 text-xs">
          <input
            type="checkbox"
            checked={autoBaseline}
            onChange={(e) => setAutoBaseline(e.target.checked)}
            className="mt-0.5 rounded border-hairline bg-transparent accent-signal-cyan"
          />
          <span>
            <span className="block font-medium text-ink">Create and activate baseline immediately</span>
            <span className="mt-0.5 block text-2xs text-ink-faint">
              Builds a baseline profile from this dataset and sets it active for incoming batches.
            </span>
          </span>
        </label>

        {autoBaseline && (
          <FormField label="Baseline name" hint="Optional. Leave blank to auto-name (e.g. Baseline v1).">
            <input
              value={baselineName}
              onChange={(e) => setBaselineName(e.target.value)}
              maxLength={120}
              className={fieldInputClass}
              placeholder="Baseline v1"
            />
          </FormField>
        )}
      </div>

      {error && (
        <p role="alert" className="mt-4 text-xs text-signal-crimson">
          {describeApiError(error)}
        </p>
      )}

      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={resetAndClose}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={!file || busy}>
          {upload.isPending
            ? 'Uploading…'
            : createBaseline.isPending
              ? 'Building baseline…'
              : autoBaseline
                ? 'Upload & create baseline'
                : 'Upload dataset'}
        </Button>
      </div>
    </DialogShell>
  )
}
