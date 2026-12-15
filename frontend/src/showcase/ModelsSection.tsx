import { motion } from 'framer-motion'
import { ArrowUpRight, Boxes, Plus } from 'lucide-react'

import { Button } from '@/components/ui/Button'
import { Chip } from '@/components/ui/Chip'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { Skeleton } from '@/components/ui/Skeleton'
import { Link } from 'react-router-dom'
import { cn } from '@/lib/cn'
import { formatNum, timeAgo } from '@/lib/format'
import { scrollToSection } from '@/lib/sections'
import type { ModelSummary } from '@/types/api'

import type { Focus } from './useFocusModel'
import { Float, Section } from './Section'

const EASE = [0.22, 1, 0.36, 1] as const

function ModelTile({ model, active, index, onPick }: { model: ModelSummary; active: boolean; index: number; onPick: () => void }) {
  const latest = model.latest_batch
  return (
    <Float speed={0.5 + (index % 3) * 0.35}>
      <motion.article
        initial={{ opacity: 0, y: 40 }}
        whileInView={{ opacity: 1, y: 0 }}
        viewport={{ amount: 0.2 }}
        transition={{ duration: 0.7, delay: (index % 3) * 0.08, ease: EASE }}
        whileHover={{ y: -5 }}
        className={cn('dw-card p-5 transition-shadow', active && 'shadow-glass-lg ring-2 ring-[#111111]/80')}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <h3 className="truncate text-[16px] tracking-tightish text-ink">{model.name}</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {model.model_version && <Chip>v{model.model_version}</Chip>}
              <Chip>{model.task_type}</Chip>
            </div>
          </div>
          {latest?.health ? <SeverityBadge severity={latest.health} /> : <Chip>no batches</Chip>}
        </div>

        <dl className="mt-5 grid grid-cols-3 gap-3 border-t border-black/[0.06] pt-4">
          <div>
            <dt className="dw-label">Mean PSI</dt>
            <dd className="dw-metric mt-1 text-[20px]">{formatNum(latest?.drift_score)}</dd>
          </div>
          <div>
            <dt className="dw-label">Batches</dt>
            <dd className="dw-metric mt-1 text-[20px]">{model.batch_count}</dd>
          </div>
          <div>
            <dt className="dw-label">Alerts</dt>
            <dd className={cn('dw-metric mt-1 text-[20px]', model.open_alerts > 0 && 'text-signal-amber')}>{model.open_alerts}</dd>
          </div>
        </dl>

        <div className="mt-5 flex items-center justify-between gap-2">
          <span className="truncate font-mono text-2xs text-ink-faint">
            {latest ? `${latest.name} · ${timeAgo(latest.created_at)}` : 'Awaiting first batch'}
          </span>
          <div className="flex shrink-0 gap-1.5">
            <Link
              to={`/models/${model.id}`}
              className="inline-flex h-8 items-center gap-1 rounded-full border border-hairline bg-white/70 px-3 text-xs text-ink-muted transition-colors hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan"
            >
              Workspace <ArrowUpRight className="h-3 w-3" aria-hidden />
            </Link>
            <Button variant="primary" className="h-8" onClick={onPick}>
              Analyse
            </Button>
          </div>
        </div>
      </motion.article>
    </Float>
  )
}

export function ModelsSection({ focus, onRegister }: { focus: Focus; onRegister: () => void }) {
  const { models, list, model, select } = focus
  return (
    <Section
      id="models"
      number="02"
      label="Models"
      title="Every model, one pulse."
      lead="Health of each registered model's latest batch. Pick one to carry it through drift, history and alerts."
      actions={
        <Button variant="primary" className="h-10 px-5" onClick={onRegister}>
          <Plus className="h-3.5 w-3.5" aria-hidden />
          Register model
        </Button>
      }
    >
      {models.isError ? (
        <div className="dw-card p-8 text-center text-sm text-ink-muted">
          {models.error instanceof Error ? models.error.message : 'Could not load models.'}{' '}
          <button className="text-signal-cyan underline" onClick={() => void models.refetch()}>
            Retry
          </button>
        </div>
      ) : models.isPending ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-[230px] rounded-2xl" />
          ))}
        </div>
      ) : list.length === 0 ? (
        <div className="dw-card flex flex-col items-center gap-3 p-12 text-center">
          <Boxes className="h-6 w-6 text-ink-faint" aria-hidden />
          <p className="text-[15px] text-ink">No models registered yet</p>
          <p className="max-w-md text-xs leading-5 text-ink-muted">
            Register one, then upload a reference dataset, create a baseline and send production batches. Or run{' '}
            <code className="font-mono text-ink">python -m scripts.seed_demo</code>.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {list.slice(0, 6).map((m, i) => (
            <ModelTile
              key={m.id}
              model={m}
              index={i}
              active={m.id === model?.id}
              onPick={() => {
                select(m.id)
                scrollToSection('drift')
              }}
            />
          ))}
        </div>
      )}
      {list.length > 6 && (
        <p className="mt-6 text-center text-xs text-ink-muted">
          Showing 6 of {list.length}. Use the picker in the next sections to switch to any model.
        </p>
      )}
    </Section>
  )
}
