import { Check, Copy, Plus } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'

const STEPS = [
  ['Register a model', 'Give it a name, its prediction column and, if you have ground truth, a target column.'],
  ['Upload a reference dataset', 'A sample of the data the model was trained or validated on. It becomes the baseline.'],
  ['Send production batches', 'Upload a file, drop it in the inbox folder, or call the API. Each batch is scored for drift.'],
] as const

const SEED = 'docker compose exec backend python -m scripts.seed_demo --suite --email <your admin email>'

export function FirstRun({ onRegister }: { onRegister?: () => void }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className="dw-card p-8 md:p-10">
      <p className="font-mono text-2xs uppercase tracking-[0.16em] text-ink-muted">Get started</p>
      <h3 className="mt-2 text-[22px] font-semibold tracking-hero text-ink">No models yet. Three steps to your first drift report.</h3>
      <ol className="mt-6 grid gap-4 md:grid-cols-3">
        {STEPS.map(([title, body], i) => (
          <li key={title} className="rounded-2xl border border-hairline bg-white/60 p-4">
            <span className="font-mono text-2xs text-ink-faint">{String(i + 1).padStart(2, '0')}</span>
            <p className="mt-1 text-[13px] text-ink">{title}</p>
            <p className="mt-1.5 text-xs leading-5 text-ink-muted">{body}</p>
          </li>
        ))}
      </ol>
      <div className="mt-6 flex flex-wrap items-center gap-3">
        {onRegister ? (
          <Button variant="primary" className="h-10 px-5" onClick={onRegister}>
            <Plus className="h-3.5 w-3.5" aria-hidden />
            Register your first model
          </Button>
        ) : (
          <p className="text-xs text-ink-muted">Ask an editor or admin to register a model.</p>
        )}
        <span className="text-xs text-ink-faint">or load six demo models:</span>
        <button
          type="button"
          onClick={() => {
            void navigator.clipboard?.writeText(SEED).then(() => {
              setCopied(true)
              window.setTimeout(() => setCopied(false), 1800)
            })
          }}
          className="inline-flex items-center gap-2 rounded-full border border-hairline bg-white/70 px-3 py-1.5 font-mono text-2xs text-ink-muted hover:text-ink"
          aria-label="Copy the demo-data command"
        >
          {copied ? <Check className="h-3 w-3 text-signal-emerald" aria-hidden /> : <Copy className="h-3 w-3" aria-hidden />}
          {copied ? 'Copied' : 'Copy demo command'}
        </button>
      </div>
    </div>
  )
}
