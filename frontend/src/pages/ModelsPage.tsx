import { motion } from 'framer-motion'
import { Boxes, Plus, Trash2 } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'

import { Button } from '@/components/ui/Button'
import { Card } from '@/components/ui/Card'
import { Chip } from '@/components/ui/Chip'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { PageHeader } from '@/components/ui/PageHeader'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { Skeleton } from '@/components/ui/Skeleton'
import { useModels } from '@/hooks/useMonitoring'
import { cn } from '@/lib/cn'
import { formatNum, timeAgo } from '@/lib/format'
import { healthTone } from '@/lib/severity'
import { toneStyles } from '@/lib/tone'
import type { ModelSummary } from '@/types/api'

import { DeleteModelDialog } from './model/DeleteModelDialog'
import { RegisterModelDialog } from './model/RegisterModelDialog'

function ModelCard({
  model,
  onDelete,
}: {
  model: ModelSummary
  onDelete: (model: ModelSummary) => void
}) {
  const latest = model.latest_batch
  const tone = healthTone(latest?.health)
  return (
    <motion.div
      whileHover={{ y: -3, transition: { duration: 0.18, ease: [0.22, 1, 0.36, 1] } }}
      whileTap={{ scale: 0.99 }}
      className="relative"
    >
      <Link
        to={`/models/${model.id}`}
        className="dw-card block p-5 transition-shadow duration-200 hover:border-hairline-strong hover:shadow-glass-lg focus-visible:outline focus-visible:outline-1 focus-visible:outline-signal-cyan"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="truncate text-[15px] text-ink">{model.name}</h3>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {model.model_version && <Chip>v{model.model_version}</Chip>}
              <Chip>{model.task_type}</Chip>
              {model.tags.filter((t) => t !== model.task_type).slice(0, 2).map((t) => (
                <Chip key={t}>{t}</Chip>
              ))}
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-1.5">
            {latest?.health ? (
              <SeverityBadge severity={latest.health} />
            ) : latest ? (
              <SeverityBadge severity={latest.status} />
            ) : (
              <Chip>no batches</Chip>
            )}
            <button
              type="button"
              aria-label={`Delete ${model.name}`}
              title="Delete model"
              onClick={(e) => {
                e.preventDefault()
                e.stopPropagation()
                onDelete(model)
              }}
              className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-hairline bg-white/80 text-ink-faint transition-colors hover:border-signal-crimson/40 hover:text-signal-crimson"
            >
              <Trash2 className="h-3 w-3" aria-hidden />
            </button>
          </div>
        </div>

      <dl className="mt-5 grid grid-cols-3 gap-4 border-t border-hairline pt-4">
        <div>
          <dt className="dw-label">Mean PSI</dt>
          <dd className={cn('dw-metric mt-1 text-[18px]', latest?.health ? toneStyles[tone].text : 'text-ink')}>
            {formatNum(latest?.drift_score)}
          </dd>
        </div>
        <div>
          <dt className="dw-label">Max PSI</dt>
          <dd className="dw-metric mt-1 text-[18px] text-ink">{formatNum(latest?.max_psi)}</dd>
        </div>
        <div>
          <dt className="dw-label">Open alerts</dt>
          <dd className={cn('dw-metric mt-1 text-[18px]', model.open_alerts > 0 ? 'text-signal-amber' : 'text-ink')}>
            {model.open_alerts}
          </dd>
        </div>
      </dl>
      <p className="mt-4 truncate font-mono text-2xs text-ink-faint">
        {latest ? `${latest.name} · ${timeAgo(latest.created_at)}` : 'Waiting for the first production batch'}
        {model.active_baseline ? ` · baseline v${model.active_baseline.version}` : ''}
      </p>
      </Link>
    </motion.div>
  )
}

export default function ModelsPage() {
  const { data, isPending, isError, error, refetch } = useModels()
  const [registering, setRegistering] = useState(false)
  const [deleting, setDeleting] = useState<ModelSummary | null>(null)
  const register = (
    <Button variant="primary" onClick={() => setRegistering(true)}>
      <Plus className="h-3.5 w-3.5" aria-hidden />
      Register model
    </Button>
  )

  return (
    <>
      <PageHeader
        title="Models"
        description="Every registered model with the health of its latest batch."
        actions={register}
      />
      {isError ? (
        <Card>
          <ErrorState
            title="Could not load models"
            message={error instanceof Error ? error.message : 'Unknown error'}
            onRetry={() => void refetch()}
          />
        </Card>
      ) : isPending ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-[190px] rounded-xl" />
          ))}
        </div>
      ) : data.length === 0 ? (
        <Card>
          <EmptyState icon={Boxes} title="No models registered yet" action={register}>
            Register a model, then upload a reference dataset and a baseline through the API. Run{' '}
            <code className="font-mono text-ink">python -m scripts.seed_demo</code> to load a demo model.
          </EmptyState>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {data.map((model) => (
            <ModelCard key={model.id} model={model} onDelete={setDeleting} />
          ))}
        </div>
      )}
      <RegisterModelDialog open={registering} onClose={() => setRegistering(false)} />
      <DeleteModelDialog
        model={deleting}
        open={Boolean(deleting)}
        onClose={() => setDeleting(null)}
      />
    </>
  )
}
