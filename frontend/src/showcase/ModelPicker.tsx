import { cn } from '@/lib/cn'
import type { ModelSummary } from '@/types/api'

export function ModelPicker({
  models,
  value,
  onChange,
}: {
  models: ModelSummary[]
  value?: string
  onChange: (id: string) => void
}) {
  if (models.length < 2) return null
  return (
    <div role="radiogroup" aria-label="Model" className="flex max-w-full flex-wrap gap-1 rounded-full border border-white/80 bg-white/55 p-1 shadow-glass backdrop-blur-xl">
      {models.map((m) => (
        <button
          key={m.id}
          type="button"
          role="radio"
          aria-checked={m.id === value}
          onClick={() => onChange(m.id)}
          className={cn(
            'h-7 max-w-[200px] truncate rounded-full px-3 text-xs transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan',
            m.id === value ? 'bg-[#111111] text-white' : 'text-ink-muted hover:text-ink',
          )}
        >
          {m.name}
        </button>
      ))}
    </div>
  )
}
