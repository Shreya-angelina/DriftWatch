import { ArrowLeft, Inbox, Layers, Pencil, Plus, Trash2, Upload } from 'lucide-react'
import { motion } from 'framer-motion'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { AlertList } from '@/components/alerts/AlertList'
import { DriftTimeline } from '@/components/charts/DriftTimeline'
import { PERFORMANCE_KEYS, PerformanceTrend } from '@/components/charts/PerformanceTrend'
import { Button } from '@/components/ui/Button'
import { Card, CardHeader } from '@/components/ui/Card'
import { ChartCard } from '@/components/ui/ChartCard'
import { Chip } from '@/components/ui/Chip'
import { EmptyState } from '@/components/ui/EmptyState'
import { ErrorState } from '@/components/ui/ErrorState'
import { Segmented } from '@/components/ui/Segmented'
import { Skeleton } from '@/components/ui/Skeleton'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import {
  useAlerts,
  useBaselines,
  useBatch,
  useBatches,
  useDatasets,
  useHistory,
  useModel,
} from '@/hooks/useMonitoring'
import { ApiError } from '@/lib/api'
import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'

import { AlertRulesPanel } from './model/AlertRulesPanel'
import { BaselineDatasetManager } from './model/BaselineDatasetManager'
import { BatchList } from './model/BatchList'
import { ComparePanel } from './model/ComparePanel'
import { CreateBaselineDialog } from './model/CreateBaselineDialog'
import { DeleteModelDialog } from './model/DeleteModelDialog'
import { EditModelDialog } from './model/EditModelDialog'
import { FeatureDrift } from './model/FeatureDrift'
import { MitigationPanel } from './model/MitigationPanel'
import { KpiStrip } from './model/KpiStrip'
import { UploadBatchDialog } from './model/UploadBatchDialog'
import { UploadDatasetDialog } from './model/UploadDatasetDialog'

export default function ModelDetailPage() {
  const { modelId = '' } = useParams()
  const navigate = useNavigate()
  const model = useModel(modelId)
  const history = useHistory(modelId)
  const batches = useBatches(modelId)
  const datasets = useDatasets(modelId)
  const baselines = useBaselines(modelId)
  const alerts = useAlerts({ modelId, status: 'open' })
  const [picked, setPicked] = useState<string>()
  const [tab, setTab] = useState<'monitoring' | 'mitigation' | 'compare' | 'rules' | 'baselines'>('monitoring')
  const [datasetOpen, setDatasetOpen] = useState(false)
  const [baselineDialog, setBaselineDialog] = useState<{ open: boolean; datasetId?: string }>({
    open: false,
  })
  const [batchOpen, setBatchOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [editOpen, setEditOpen] = useState(false)

  const points = history.data ?? []
  const selectedId = picked ?? points.at(-1)?.batch_id ?? batches.data?.[0]?.id
  const batch = useBatch(selectedId)

  if (model.isError) {
    const notFound = model.error instanceof ApiError && model.error.status === 404
    return (
      <Card>
        <ErrorState
          title={notFound ? 'Model not found' : 'Could not load model'}
          message={model.error instanceof Error ? model.error.message : 'Unknown error'}
          onRetry={notFound ? undefined : () => void model.refetch()}
        />
      </Card>
    )
  }
  if (model.isPending) return <Skeleton className="h-[420px] rounded-xl" />

  const m = model.data
  const keys = PERFORMANCE_KEYS[m.task_type]
  const datasetList = datasets.data ?? []
  const baselineList = baselines.data ?? []

  return (
    <motion.div
      initial={{ opacity: 0, y: 64 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.75, ease: [0.22, 1, 0.36, 1] }}
    >
      <Link to="/#models" className="mb-4 inline-flex items-center gap-1.5 text-xs text-ink-muted hover:text-ink">
        <ArrowLeft className="h-3 w-3" aria-hidden />
        Models
      </Link>

      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-[22px] leading-7 text-ink">{m.name}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-1.5">
            {m.model_version && <Chip>v{m.model_version}</Chip>}
            <Chip>{m.task_type}</Chip>
            <Chip>prediction: {m.prediction_column}</Chip>
            {m.target_column && <Chip>target: {m.target_column}</Chip>}
            {m.active_baseline && <Chip>baseline v{m.active_baseline.version}</Chip>}
          </div>
          {m.description && <p className="mt-3 max-w-xl text-[13px] text-ink-muted">{m.description}</p>}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {m.latest_batch?.health && <SeverityBadge severity={m.latest_batch.health} className="h-7" />}
          <Button onClick={() => setDatasetOpen(true)}>
            <Upload className="h-3.5 w-3.5" aria-hidden />
            Upload dataset
          </Button>
          {datasetList.length > 0 && (
            <Button onClick={() => setBaselineDialog({ open: true })}>
              <Layers className="h-3.5 w-3.5" aria-hidden />
              New baseline
            </Button>
          )}
          <Button
            variant="primary"
            disabled={baselineList.length === 0}
            onClick={() => setBatchOpen(true)}
            title={baselineList.length === 0 ? 'Create a baseline before uploading batches' : undefined}
          >
            <Plus className="h-3.5 w-3.5" aria-hidden />
            Upload batch
          </Button>
          <button
            type="button"
            aria-label={`Edit ${m.name}`}
            title="Edit model"
            onClick={() => setEditOpen(true)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-hairline bg-white/80 text-ink-muted transition-colors hover:border-hairline-strong hover:text-ink"
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden />
          </button>
          <button
            type="button"
            aria-label={`Delete ${m.name}`}
            title="Delete model"
            onClick={() => setDeleteOpen(true)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-hairline bg-white/80 text-ink-muted transition-colors hover:border-signal-crimson/40 hover:text-signal-crimson"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden />
          </button>
        </div>
      </div>

      <div className="mb-4 flex items-center justify-between gap-4">
        <Segmented
          label="Model view"
          value={tab}
          onChange={setTab}
          options={[
            { value: 'monitoring', label: `Monitoring (${m.batch_count})` },
            { value: 'mitigation', label: 'Mitigation' },
            { value: 'compare', label: 'Compare' },
            { value: 'rules', label: 'Alert rules' },
            {
              value: 'baselines',
              label: `Datasets & Baselines (${datasetList.length} / ${baselineList.length})`,
            },
          ]}
        />
      </div>

      {tab === 'rules' ? (
        <AlertRulesPanel modelId={m.id} task={m.task_type} />
      ) : tab === 'mitigation' ? (
        <MitigationPanel modelId={m.id} />
      ) : tab === 'compare' ? (
        <ComparePanel modelId={m.id} batches={batches.data ?? []} />
      ) : tab === 'baselines' ? (
        <BaselineDatasetManager
          modelId={m.id}
          datasets={datasetList}
          baselines={baselineList}
          onUploadDataset={() => setDatasetOpen(true)}
          onCreateBaseline={(datasetId) => setBaselineDialog({ open: true, datasetId })}
        />
      ) : !m.active_baseline || m.batch_count === 0 ? (
        <div className="space-y-4">
          <Card>
            <EmptyState icon={Inbox} title={!m.active_baseline ? 'No active baseline yet' : 'No batches yet'}>
              {!m.active_baseline ? (
                <>
                  Upload a reference dataset and create an active baseline, then upload production
                  batches to start monitoring.
                  <div className="mt-4 flex flex-wrap justify-center gap-2">
                    <Button variant="primary" onClick={() => setDatasetOpen(true)}>
                      <Upload className="h-3.5 w-3.5" aria-hidden />
                      Upload reference dataset
                    </Button>
                    {datasetList.length > 0 && (
                      <Button onClick={() => setBaselineDialog({ open: true })}>
                        <Layers className="h-3.5 w-3.5" aria-hidden />
                        Create baseline
                      </Button>
                    )}
                  </div>
                </>
              ) : (
                <>
                  Upload a production batch to compare it against{' '}
                  <span className="text-ink">{m.active_baseline.name}</span>.
                  <div className="mt-4 flex justify-center">
                    <Button variant="primary" onClick={() => setBatchOpen(true)}>
                      <Plus className="h-3.5 w-3.5" aria-hidden />
                      Upload production batch
                    </Button>
                  </div>
                </>
              )}
            </EmptyState>
          </Card>

          {(datasetList.length > 0 || baselineList.length > 0) && (
            <BaselineDatasetManager
              modelId={m.id}
              datasets={datasetList}
              baselines={baselineList}
              onUploadDataset={() => setDatasetOpen(true)}
              onCreateBaseline={(datasetId) => setBaselineDialog({ open: true, datasetId })}
            />
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <KpiStrip model={m} batch={batch.data} loading={batch.isPending} />

          <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <ChartCard
              title="Drift over time"
              description="Mean and maximum PSI per batch. Click a point to inspect that batch."
              legend={[
                { label: 'Mean PSI', color: VIZ.current },
                { label: 'Max PSI', color: VIZ.accent },
              ]}
              table={{
                columns: ['Batch', 'Mean PSI', 'Max PSI', 'Health'],
                rows: points.map((p) => [p.name, formatNum(p.drift_score), formatNum(p.max_psi), p.health ?? '—']),
              }}
              loading={history.isFetching}
            >
              <DriftTimeline
                points={points}
                selectedId={selectedId}
                warning={0.1}
                critical={0.25}
                onSelect={setPicked}
              />
            </ChartCard>
            <ChartCard
              title="Performance"
              description="From ground-truth labels, per batch."
              legend={keys.map((k) => ({ label: k.label, color: k.color }))}
              table={{
                columns: ['Batch', ...keys.map((k) => k.label)],
                rows: points.map((p) => [p.name, ...keys.map((k) => formatNum(p.metrics[k.key]))]),
              }}
            >
              {points.some((p) => keys.some((k) => p.metrics[k.key] != null)) ? (
                <PerformanceTrend points={points} task={m.task_type} />
              ) : (
                <p className="px-4 py-16 text-center text-xs text-ink-muted">
                  No ground-truth labels in these batches
                  {m.target_column ? '' : ' (this model has no target column)'}.
                </p>
              )}
            </ChartCard>
          </div>

          <div className="grid items-start gap-4 lg:grid-cols-[300px_minmax(0,1fr)]">
            <BatchList batches={batches.data ?? []} selectedId={selectedId} onSelect={setPicked} />
            {batch.data ? <FeatureDrift batch={batch.data} /> : <Skeleton className="h-[360px] rounded-xl" />}
          </div>

          {alerts.data && alerts.data.length > 0 && (
            <Card>
              <CardHeader title="Open alerts" description="Rules this model has broken." />
              <div className="mt-3 border-t border-hairline">
                <AlertList alerts={alerts.data} />
              </div>
            </Card>
          )}
        </div>
      )}

      <UploadDatasetDialog
        modelId={m.id}
        hasActiveBaseline={Boolean(m.active_baseline)}
        open={datasetOpen}
        onClose={() => setDatasetOpen(false)}
      />

      <CreateBaselineDialog
        modelId={m.id}
        datasets={datasetList}
        initialDatasetId={baselineDialog.datasetId}
        open={baselineDialog.open}
        onClose={() => setBaselineDialog({ open: false })}
      />

      <UploadBatchDialog
        modelId={m.id}
        baselines={baselineList}
        open={batchOpen}
        onClose={() => setBatchOpen(false)}
        onUploaded={(batchId) => {
          setPicked(batchId)
          setTab('monitoring')
        }}
      />

      <EditModelDialog model={m} open={editOpen} onClose={() => setEditOpen(false)} />

      <DeleteModelDialog
        model={m}
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        onDeleted={() => navigate('/models')}
      />
    </motion.div>
  )
}
