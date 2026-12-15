import { useEffect, useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useUpdateModel } from '@/hooks/useMonitoring'
import type { ModelSummary } from '@/types/api'

import { describeApiError, DialogShell, fieldInputClass, FormField } from './DialogShell'

export function parseTags(text: string): string[] {
  return [...new Set(text.split(',').map((t) => t.trim()).filter(Boolean))].slice(0, 20)
}

export function EditModelDialog({ model, open, onClose }: { model: ModelSummary; open: boolean; onClose: () => void }) {
  const update = useUpdateModel(model.id)
  const [name, setName] = useState(model.name)
  const [version, setVersion] = useState(model.model_version ?? '')
  const [description, setDescription] = useState(model.description ?? '')
  const [tags, setTags] = useState(model.tags.join(', '))
  const [active, setActive] = useState(model.is_active)

  useEffect(() => {
    if (open) {
      setName(model.name)
      setVersion(model.model_version ?? '')
      setDescription(model.description ?? '')
      setTags(model.tags.join(', '))
      setActive(model.is_active)
      update.reset()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, model.id])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    update.mutate(
      {
        name: name.trim(),
        model_version: version.trim() || null,
        description: description.trim() || null,
        tags: parseTags(tags),
        is_active: active,
      },
      { onSuccess: onClose },
    )
  }

  return (
    <DialogShell
      open={open}
      onClose={onClose}
      title="Edit model"
      description="The column contract is fixed because datasets and baselines are profiled against it."
      onSubmit={submit}
    >
      <div className="mt-5 grid gap-4">
        <FormField label="Name">
          <input className={fieldInputClass} value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} />
        </FormField>
        <FormField label="Version">
          <input className={fieldInputClass} value={version} onChange={(e) => setVersion(e.target.value)} maxLength={64} />
        </FormField>
        <FormField label="Description">
          <textarea
            className={`${fieldInputClass} h-20 resize-none py-2`}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={2000}
          />
        </FormField>
        <FormField label="Tags" hint="Comma-separated.">
          <input className={fieldInputClass} value={tags} onChange={(e) => setTags(e.target.value)} />
        </FormField>
        <label className="flex items-center gap-2 text-xs text-ink-muted">
          <input type="checkbox" className="h-3.5 w-3.5 accent-[#111111]" checked={active} onChange={(e) => setActive(e.target.checked)} />
          Active (inactive models stay visible but are skipped by dashboards)
        </label>
      </div>
      {update.isError && (
        <p role="alert" className="mt-4 text-xs text-signal-crimson">
          {describeApiError(update.error)}
        </p>
      )}
      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={onClose}>Cancel</Button>
        <Button type="submit" variant="primary" disabled={update.isPending}>
          {update.isPending ? 'Saving…' : 'Save changes'}
        </Button>
      </div>
    </DialogShell>
  )
}
