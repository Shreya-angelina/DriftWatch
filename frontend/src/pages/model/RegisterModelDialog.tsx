import { X } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { useCreateModel } from '@/hooks/useMonitoring'
import { ApiError } from '@/lib/api'
import type { ModelCreate, TaskType } from '@/types/api'

const input =
  'h-9 w-full rounded-xl border border-hairline bg-white px-3 text-[13px] text-ink placeholder:text-ink-faint focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan'

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="dw-label">{label}</span>
      <div className="mt-1.5">{children}</div>
      {hint && <span className="mt-1 block text-2xs text-ink-faint">{hint}</span>}
    </label>
  )
}

function describe(error: unknown): string {
  if (error instanceof ApiError && Array.isArray(error.details)) {
    const first = error.details[0] as { loc?: string[]; msg?: string } | undefined
    if (first?.msg) return `${first.loc?.slice(1).join('.') ?? 'field'}: ${first.msg}`
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}

export function RegisterModelDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  const navigate = useNavigate()
  const create = useCreateModel()
  const [task, setTask] = useState<TaskType>('classification')

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const text = (key: string) => String(form.get(key) ?? '').trim() || null
    const payload: ModelCreate = {
      name: String(form.get('name')).trim(),
      description: text('description'),
      model_version: text('model_version'),
      task_type: task,
      prediction_column: String(form.get('prediction_column')).trim(),
      probability_column: task === 'classification' ? text('probability_column') : null,
      target_column: text('target_column'),
      timestamp_column: text('timestamp_column'),
    }
    create.mutate(payload, {
      onSuccess: (model) => {
        onClose()
        navigate(`/models/${model.id}`)
      },
    })
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      className="m-auto w-[min(520px,calc(100vw-32px))] rounded-2xl border border-hairline bg-white/95 p-0 text-ink shadow-glass-lg backdrop-blur-xl backdrop:bg-ink/20 backdrop:backdrop-blur-sm"
    >
      <form onSubmit={submit} className="p-6">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-[16px] text-ink">Register a model</h2>
            <p className="mt-1 text-xs text-ink-muted">Tell DriftWatch how this model&apos;s data is laid out.</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="text-ink-muted hover:text-ink">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="mt-5 grid grid-cols-2 gap-4">
          <div className="col-span-2 sm:col-span-1">
            <Field label="Name">
              <input name="name" required maxLength={120} className={input} placeholder="churn-predictor" />
            </Field>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <Field label="Version">
              <input name="model_version" maxLength={64} className={input} placeholder="1.0.0" />
            </Field>
          </div>
          <div className="col-span-2">
            <Field label="Task">
              <select value={task} onChange={(e) => setTask(e.target.value as TaskType)} className={input}>
                <option value="classification">Classification</option>
                <option value="regression">Regression</option>
              </select>
            </Field>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <Field label="Prediction column">
              <input name="prediction_column" required className={input} placeholder="predicted_label" />
            </Field>
          </div>
          <div className="col-span-2 sm:col-span-1">
            <Field label="Ground-truth column" hint="Optional. Enables performance monitoring.">
              <input name="target_column" className={input} placeholder="actual_label" />
            </Field>
          </div>
          {task === 'classification' && (
            <div className="col-span-2 sm:col-span-1">
              <Field label="Probability column" hint="Optional. Adds ROC-AUC and score drift.">
                <input name="probability_column" className={input} placeholder="score" />
              </Field>
            </div>
          )}
          <div className="col-span-2 sm:col-span-1">
            <Field label="Timestamp column" hint="Optional. Sets each batch's time window.">
              <input name="timestamp_column" className={input} placeholder="event_time" />
            </Field>
          </div>
          <div className="col-span-2">
            <Field label="Description">
              <input name="description" maxLength={2000} className={input} />
            </Field>
          </div>
        </div>

        {create.isError && (
          <p role="alert" className="mt-4 text-xs text-signal-crimson">
            {describe(create.error)}
          </p>
        )}
        <div className="mt-6 flex justify-end gap-2">
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="primary" disabled={create.isPending}>
            {create.isPending ? 'Registering…' : 'Register model'}
          </Button>
        </div>
      </form>
    </dialog>
  )
}
