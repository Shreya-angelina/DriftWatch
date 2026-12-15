import { Card, CardBody } from '@/components/ui/Card'
import { Metric } from '@/components/ui/Metric'
import { formatInt, formatNum } from '@/lib/format'
import { healthTone } from '@/lib/severity'
import type { BatchDetail, ModelSummary } from '@/types/api'

interface Props {
  model: ModelSummary
  batch?: BatchDetail
  loading: boolean
}

function deltaHint(delta: number | undefined, higherIsBetter: boolean) {
  if (delta == null) return undefined
  const worse = higherIsBetter ? delta < 0 : delta > 0
  return (
    <span className={worse ? 'text-signal-crimson' : 'text-signal-emerald'}>
      {delta > 0 ? '+' : ''}
      {delta.toFixed(3)} vs baseline
    </span>
  )
}

export function KpiStrip({ model, batch, loading }: Props) {
  const tone = healthTone(batch?.health)
  const perf = batch?.performance
  const classification = model.task_type === 'classification'
  const primary = classification ? 'accuracy' : 'rmse'

  return (
    <Card>
      <CardBody className="pt-5">
        <div className="grid grid-cols-2 gap-x-6 gap-y-6 md:grid-cols-3 lg:grid-cols-6 lg:divide-x lg:divide-hairline [&>*:not(:first-child)]:lg:pl-6">
          <Metric label="Mean PSI" loading={loading} value={formatNum(batch?.drift_score)} tone={tone} hint={batch?.name} />
          <Metric label="Max PSI" loading={loading} value={formatNum(batch?.max_psi)} />
          <Metric
            label="Drifted features"
            loading={loading}
            value={batch ? `${batch.drifted_feature_count ?? 0}/${batch.total_feature_count ?? 0}` : '—'}
          />
          <Metric label="Prediction PSI" loading={loading} value={formatNum(batch?.prediction_psi)} />
          <Metric
            label={classification ? 'Accuracy' : 'RMSE'}
            loading={loading}
            value={formatNum(perf?.[primary])}
            hint={deltaHint(perf?.details.delta?.[primary], classification)}
          />
          <Metric
            label="Rows analysed"
            loading={loading}
            value={batch ? formatInt(batch.row_count) : '—'}
            hint={perf ? `${formatInt(perf.labeled_rows)} labelled` : undefined}
          />
        </div>
      </CardBody>
    </Card>
  )
}
