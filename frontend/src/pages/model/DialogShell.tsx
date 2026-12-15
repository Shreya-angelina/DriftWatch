import { Upload, X } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'

import { ApiError } from '@/lib/api'
import { cn } from '@/lib/cn'

export const fieldInputClass =
  'h-9 w-full rounded-xl border border-hairline bg-white px-3 text-[13px] text-ink placeholder:text-ink-faint focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan'

export function FormField({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: ReactNode
}) {
  return (
    <div className="block">
      <span className="dw-label">{label}</span>
      <div className="mt-1.5">{children}</div>
      {hint && <span className="mt-1 block text-2xs text-ink-faint">{hint}</span>}
    </div>
  )
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError && Array.isArray(error.details)) {
    const first = error.details[0] as { loc?: string[]; msg?: string } | undefined
    if (first?.msg) return `${first.loc?.slice(1).join('.') ?? 'field'}: ${first.msg}`
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}

export function FileDropInput({
  file,
  onSelect,
  accept = '.csv,.parquet',
  placeholder = 'Choose a CSV or Parquet file',
}: {
  file: File | null
  onSelect: (file: File | null) => void
  accept?: string
  placeholder?: string
}) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  function pick(selected: File | null) {
    onSelect(selected)
    if (inputRef.current) inputRef.current.value = ''
  }

  return (
    <div
      role="button"
      tabIndex={0}
      onClick={() => inputRef.current?.click()}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault()
          inputRef.current?.click()
        }
      }}
      onDragOver={(e) => {
        e.preventDefault()
        setDragging(true)
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault()
        setDragging(false)
        const dropped = e.dataTransfer.files?.[0] ?? null
        if (dropped) pick(dropped)
      }}
      className={cn(
        'flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-dashed px-3.5 py-3 text-xs transition-colors',
        'focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan',
        dragging || file
          ? 'border-signal-cyan/50 bg-pastel-periwinkle/35 text-ink'
          : 'border-hairline-strong bg-graphite-raised/60 text-ink-muted hover:border-ink-muted hover:text-ink',
      )}
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <Upload className="h-4 w-4 shrink-0 text-signal-cyan" aria-hidden />
        <div className="min-w-0">
          <p className="truncate font-medium text-ink">{file ? file.name : placeholder}</p>
          <p className="text-2xs text-ink-faint">
            {file ? `${(file.size / 1024).toFixed(1)} KB` : 'Click or drop a .csv or .parquet file'}
          </p>
        </div>
      </div>
      <span className="shrink-0 rounded-md border border-hairline px-2 py-1 text-2xs text-ink-muted">
        Browse
      </span>
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="sr-only"
        onChange={(e) => pick(e.target.files?.[0] ?? null)}
      />
    </div>
  )
}

export function DialogShell({
  open,
  onClose,
  title,
  description,
  onSubmit,
  children,
}: {
  open: boolean
  onClose: () => void
  title: string
  description: string
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (!dialog) return
    if (open && !dialog.open) dialog.showModal()
    if (!open && dialog.open) dialog.close()
  }, [open])

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      className="m-auto w-[min(520px,calc(100vw-32px))] rounded-2xl border border-hairline bg-white/95 p-0 text-ink shadow-glass-lg backdrop-blur-xl backdrop:bg-ink/20 backdrop:backdrop-blur-sm"
    >
      <form onSubmit={onSubmit} className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-[16px] text-ink">{title}</h2>
            <p className="mt-1 text-xs text-ink-muted">{description}</p>
          </div>
          <button type="button" onClick={onClose} aria-label="Close" className="text-ink-muted hover:text-ink">
            <X className="h-4 w-4" />
          </button>
        </div>
        {children}
      </form>
    </dialog>
  )
}
