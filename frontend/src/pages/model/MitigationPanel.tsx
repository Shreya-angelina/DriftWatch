import { AlertTriangle, CheckCircle2, Download, Eye, Rocket, Scale, ShieldCheck, Sparkles } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Chip } from '@/components/ui/Chip'
import { ErrorState } from '@/components/ui/ErrorState'
import { Skeleton } from '@/components/ui/Skeleton'
import { useMitigation, useRequestRetrain, useRetrainJobs, useRetrainPreview } from '@/hooks/useMonitoring'
import { useAuth } from '@/lib/auth'
import { api } from '@/lib/api'
import { cn } from '@/lib/cn'
import { formatNum } from '@/lib/format'
import type { MitigationCategory, RetrainOptions, Urgency } from '@/types/api'

const URGENCY: Record<Urgency, { label: string; icon: typeof Eye; tone: string }> = {
  now: { label: 'Act now', icon: AlertTriangle, tone: 'text-signal-crimson border-signal-crimson/30 bg-signal-crimson/5' },
  schedule: { label: 'Plan a retrain', icon: Scale, tone: 'text-signal-amber border-signal-amber/30 bg-signal-amber/5' },
  monitor: { label: 'Keep watching', icon: Eye, tone: 'text-ink border-hairline bg-white/60' },
  none: { label: 'All clear', icon: CheckCircle2, tone: 'text-signal-emerald border-signal-emerald/30 bg-signal-emerald/5' },
}

const CATEGORY: Record<MitigationCategory, string> = {
  retrain: 'Retrain',
  recalibrate: 'Recalibrate',
  data_quality: 'Data quality',
  encoder: 'Encoders',
  labels: 'Labels',
  investigate: 'Investigate',
}

function summarise(r?: { metrics: Record<string, number>; holdout_rows: number }) {
  if (!r) return 'trained'
  const [k, v] = Object.entries(r.metrics)[0] ?? ['', 0]
  return `candidate ready · ${k} ${v.toFixed(3)}`
}

function RetrainPipeline({ modelId, options, ready }: { modelId: string; options: RetrainOptions; ready: boolean }) {
  const { can } = useAuth()
  const jobs = useRetrainJobs(modelId)
  const request = useRequestRetrain(modelId)
  const o = jobs.data
  const builtin = o?.mode !== 'webhook'
  const blocked = !can('editor')
      ? 'Editors and admins can trigger retrains.'
      : !ready
        ? 'Analyse a batch first.'
        : null

  return (
    <Card className="self-start">
      <CardHeader
        title="Retrain pipeline"
        description={
          o?.auto
            ? `Automatic: fires when a batch reaches “Act now” (at most once per ${o.cooldown_hours} h).`
            : builtin
              ? 'Trains a candidate model here on the weighted set and scores it on recent rows. Set RETRAIN_WEBHOOK_URL to use your own pipeline instead.'
              : 'Send a signed request to your training pipeline with a one-time dataset link.'
        }
        action={<Rocket className="h-4 w-4 text-ink-muted" aria-hidden />}
      />
      <CardBody className="space-y-3">
        <Button
          variant="primary"
          className="w-full"
          disabled={Boolean(blocked) || request.isPending}
          title={blocked ?? undefined}
          onClick={() => {
            if (window.confirm('Retrain this model now?')) request.mutate(options)
          }}
        >
          {request.isPending ? (builtin ? 'Training…' : 'Sending…') : 'Trigger retrain'}
        </Button>
        {blocked && <p className="text-2xs text-ink-muted">{blocked}</p>}
        {request.isError && (
          <p role="alert" className="text-xs text-signal-crimson">
            {(request.error as Error).message}
          </p>
        )}
        {o && o.jobs.length > 0 && (
          <ul className="space-y-1.5 border-t border-hairline pt-3">
            {o.jobs.slice(0, 5).map((j) => (
              <li key={j.id} className="flex items-center justify-between gap-2 text-2xs">
                <span className="text-ink-muted">
                  {new Date(j.created_at).toLocaleString()} · {j.trigger}
                  {j.requested_by && j.trigger === 'manual' ? ` · ${j.requested_by}` : ''}
                </span>
                <span
                  title={j.error ?? (j.downloaded_at ? 'Dataset fetched by the pipeline' : 'Waiting for the pipeline to fetch the dataset')}
                  className={j.status === 'failed' ? 'text-signal-crimson' : 'text-signal-emerald'}
                >
                  {j.status === 'completed'
                    ? summarise(j.options?.result)
                    : j.status === 'sent'
                      ? j.downloaded_at
                        ? 'fetched'
                        : 'sent'
                      : 'failed'}
                </span>
              </li>
            ))}
          </ul>
        )}
      </CardBody>
    </Card>
  )
}

export function MitigationPanel({ modelId }: { modelId: string }) {
  const plan = useMitigation(modelId)
  const [options, setOptions] = useState<RetrainOptions>({ batches: 3, recentWeight: 2, importance: true })
  const [showAll, setShowAll] = useState(false)
  const preview = useRetrainPreview(modelId, options, Boolean(plan.data?.batch_id))

  if (plan.isLoading) return <Skeleton className="h-64 w-full" />
  if (plan.isError || !plan.data) return <ErrorState message={(plan.error as Error | null)?.message ?? "Could not load recommendations."} onRetry={() => plan.refetch()} />
  const p = plan.data
  const u = URGENCY[p.urgency]
  const w = preview.data?.weighting

  return (
    <div className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
      <div className="space-y-5">
        <div className={cn('flex items-start gap-3 rounded-2xl border px-5 py-4', u.tone)}>
          <u.icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          <div>
            <p className="font-mono text-2xs uppercase tracking-[0.16em]">{u.label}</p>
            <p className="mt-1 text-sm text-ink">{p.headline}</p>
            {p.batch_name && <p className="mt-1 text-xs text-ink-muted">Based on batch “{p.batch_name}”.</p>}
          </div>
        </div>

        {p.sustained.length > 0 && (
          <Card>
            <CardHeader title="Sustained drift" description="Features out of range in several batches in a row; unlikely to be noise." />
            <CardBody className="flex flex-wrap gap-2">
              {p.sustained.map((s) => (
                <Chip key={s.column} className="text-ink">
                  {s.column} · {s.consecutive_batches} batches
                </Chip>
              ))}
            </CardBody>
          </Card>
        )}

        <Card>
          <CardHeader title="Recommended actions" description="Highest priority first. Each one shows the numbers behind it." />
          <CardBody className="space-y-3">
            {p.actions.length === 0 && (
              <p className="flex items-center gap-2 text-sm text-ink-muted">
                <ShieldCheck className="h-4 w-4 text-signal-emerald" aria-hidden />
                Nothing to do. Keep uploading batches and this page will update.
              </p>
            )}
            {(showAll ? p.actions : p.actions.slice(0, 3)).map((a, i) => (
              <article key={a.id} className="rounded-xl border border-hairline bg-white/60 p-4">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-2xs text-ink-faint">{String(i + 1).padStart(2, '0')}</span>
                  <h3 className="text-[13px] text-ink">{a.title}</h3>
                  <Chip className="ml-auto">{CATEGORY[a.category]}</Chip>
                </div>
                <p className="mt-2 text-xs leading-5 text-ink-muted">{a.detail}</p>
                {a.evidence.length > 0 && (
                  <ul className="mt-2 space-y-0.5 font-mono text-2xs text-ink-muted">
                    {a.evidence.map((e) => (
                      <li key={e}>· {e}</li>
                    ))}
                  </ul>
                )}
              </article>
            ))}
            {p.actions.length > 3 && (
              <button
                type="button"
                onClick={() => setShowAll((v) => !v)}
                className="w-full rounded-xl border border-dashed border-hairline py-2 text-xs text-ink-muted hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan"
              >
                {showAll ? 'Show top 3 only' : `Show all ${p.actions.length} actions`}
              </button>
            )}
          </CardBody>
        </Card>
      </div>

      <div className="space-y-5 self-start">
      <Card className="self-start">
        <CardHeader
          title="Retraining set builder"
          description="Reference data plus recent production, re-weighted toward what the model now sees."
          action={<Sparkles className="h-4 w-4 text-ink-muted" aria-hidden />}
        />
        <CardBody className="space-y-4">
          {!p.batch_id ? (
            <p className="text-xs text-ink-muted">Upload and analyse a batch to build a retraining set.</p>
          ) : (
            <>
              <label className="block text-xs text-ink-muted">
                Recent batches to include: <span className="text-ink">{options.batches}</span>
                <input
                  type="range"
                  min={1}
                  max={12}
                  value={options.batches}
                  onChange={(e) => setOptions({ ...options, batches: Number(e.target.value) })}
                  className="mt-1 w-full accent-ink"
                />
              </label>
              <label className="block text-xs text-ink-muted">
                Weight of recent rows: <span className="text-ink">{options.recentWeight}×</span>
                <input
                  type="range"
                  min={0.5}
                  max={10}
                  step={0.5}
                  value={options.recentWeight}
                  onChange={(e) => setOptions({ ...options, recentWeight: Number(e.target.value) })}
                  className="mt-1 w-full accent-ink"
                />
              </label>
              <label className="flex items-start gap-2 text-xs text-ink-muted">
                <input
                  type="checkbox"
                  checked={options.importance}
                  onChange={(e) => setOptions({ ...options, importance: e.target.checked })}
                  className="mt-0.5 accent-ink"
                />
                <span>
                  <span className="text-ink">Importance-weight the reference rows.</span> Rows that still look like
                  production count more; rows from a world that no longer exists count less.
                </span>
              </label>

              {preview.isError ? (
                <p className="rounded-lg border border-signal-crimson/30 bg-signal-crimson/5 p-3 text-xs text-signal-crimson">
                  {(preview.error as Error).message}
                </p>
              ) : preview.data ? (
                <dl className="grid grid-cols-2 gap-x-4 gap-y-2 rounded-xl border border-hairline bg-white/60 p-3 text-xs">
                  <dt className="text-ink-muted">Reference rows</dt>
                  <dd className="text-right text-ink">{preview.data.reference_rows.toLocaleString()}</dd>
                  <dt className="text-ink-muted">Recent rows</dt>
                  <dd className="text-right text-ink">{preview.data.recent_rows.toLocaleString()}</dd>
                  {preview.data.recent_unlabeled_dropped > 0 && (
                    <>
                      <dt className="text-ink-muted">Unlabelled, skipped</dt>
                      <dd className="text-right text-ink">{preview.data.recent_unlabeled_dropped.toLocaleString()}</dd>
                    </>
                  )}
                  {w?.method === 'importance' && (
                    <>
                      <dt className="text-ink-muted">Shift detectability</dt>
                      <dd className="text-right text-ink" title="Domain-classifier AUC: 0.5 means reference and production look identical, 1.0 means trivially separable">
                        AUC {formatNum(w.domain_auc)}
                      </dd>
                      <dt className="text-ink-muted">Effective reference size</dt>
                      <dd className="text-right text-ink">{Math.round(w.effective_sample_size ?? 0).toLocaleString()}</dd>
                      <dt className="text-ink-muted">Weight range</dt>
                      <dd className="text-right text-ink">
                        {formatNum(w.min_weight)} – {formatNum(w.max_weight)}
                      </dd>
                    </>
                  )}
                </dl>
              ) : (
                <Skeleton className="h-28 w-full" />
              )}
              {w?.note && <p className="text-2xs text-ink-muted">{w.note}</p>}

              <a href={api.retrainDatasetUrl(modelId, options)} download className="block">
                <Button variant="primary" className="w-full" disabled={!preview.data}>
                  <Download className="mr-2 h-3.5 w-3.5" aria-hidden />
                  Download weighted CSV
                </Button>
              </a>
              <p className="text-2xs leading-4 text-ink-faint">
                Columns: features{preview.data?.target_column ? `, ${preview.data.target_column}` : ''}, <code>source</code>,{' '}
                <code>sample_weight</code>. Pass <code>sample_weight</code> to <code>fit()</code> in scikit-learn, XGBoost or
                LightGBM. Hold out the newest batch to validate the new model.
              </p>
            </>
          )}
        </CardBody>
      </Card>
      <RetrainPipeline modelId={modelId} options={options} ready={Boolean(p.batch_id)} />
      </div>
    </div>
  )
}
