import type { FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useDeleteModel } from '@/hooks/useMonitoring'
import type { ModelSummary } from '@/types/api'

import { describeApiError, DialogShell } from './DialogShell'

export function DeleteModelDialog({
  model,
  open,
  onClose,
  onDeleted,
}: {
  model: Pick<ModelSummary, 'id' | 'name' | 'dataset_count' | 'baseline_count' | 'batch_count'> | null
  open: boolean
  onClose: () => void
  onDeleted?: () => void
}) {
  const remove = useDeleteModel()

  function resetAndClose() {
    remove.reset()
    onClose()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!model) return
    remove.mutate(model.id, {
      onSuccess: () => {
        resetAndClose()
        onDeleted?.()
      },
    })
  }

  return (
    <DialogShell
      open={open}
      onClose={resetAndClose}
      title="Delete model"
      description="This permanently removes the model and all associated datasets, baselines, batches, and alerts."
      onSubmit={submit}
    >
      {model && (
        <div className="mt-4 rounded-xl border border-hairline bg-graphite-raised/70 px-3.5 py-3 text-xs">
          <p className="font-medium text-ink">{model.name}</p>
          <p className="mt-1 font-mono text-2xs text-ink-muted">
            {model.dataset_count} dataset(s) · {model.baseline_count} baseline(s) · {model.batch_count}{' '}
            batch(es)
          </p>
        </div>
      )}

      {remove.isError && (
        <p role="alert" className="mt-4 text-xs text-signal-crimson">
          {describeApiError(remove.error)}
        </p>
      )}

      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={resetAndClose}>Cancel</Button>
        <Button
          type="submit"
          disabled={!model || remove.isPending}
          className="border-signal-crimson bg-signal-crimson text-white hover:bg-rose-700"
        >
          {remove.isPending ? 'Deleting…' : 'Delete model'}
        </Button>
      </div>
    </DialogShell>
  )
}
