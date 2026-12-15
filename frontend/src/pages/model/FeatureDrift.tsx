import { useEffect, useState } from 'react'

import { ColumnTrend } from '@/components/charts/ColumnTrend'
import { DistributionChart } from '@/components/charts/DistributionChart'
import { Card, CardBody, CardHeader } from '@/components/ui/Card'
import { Chip } from '@/components/ui/Chip'
import { ChartCard } from '@/components/ui/ChartCard'
import { PsiMeter } from '@/components/ui/PsiMeter'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { useColumnHistory } from '@/hooks/useMonitoring'
import { cn } from '@/lib/cn'
import { formatNum, formatPct, formatPValue } from '@/lib/format'
import { VIZ, healthTone } from '@/lib/severity'
import type { BatchDetail, DriftResult } from '@/types/api'

function test(result: DriftResult): string {
  if (result.ks_statistic != null) return `KS ${formatNum(result.ks_statistic, 2)} · p ${formatPValue(result.ks_p_value)}`
  if (result.chi2_p_value != null) return `χ² p ${formatPValue(result.chi2_p_value)}`
  return '—'
}

function summaryLine(summary: Record<string, unknown>): string {
  const num = (k: string) => (typeof summary[k] === 'number' ? (summary[k] as number) : null)
  if (num('mean') != null) {
    const fmt = (v: number | null) => (v == null ? '—' : Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(2))
    return `mean ${fmt(num('mean'))} · median ${fmt(num('median'))} · missing ${formatPct(num('null_fraction'), 1)}`
  }
  const top = summary.top as { value: string; fraction: number }[] | undefined
  return top?.[0] ? `top ${top[0].value} ${formatPct(top[0].fraction)} · missing ${formatPct(num('null_fraction'), 1)}` : '—'
}

export function FeatureDrift({ batch }: { batch: BatchDetail }) {
  const rows = batch.drift_results
  const [selectedId, setSelectedId] = useState<string>()
  useEffect(() => setSelectedId(undefined), [batch.id])
  const selected = rows.find((r) => r.id === selectedId) ?? rows.find((r) => r.scope === 'feature') ?? rows[0]
  const trend = useColumnHistory(batch.model_id, selected?.column_name)

  if (batch.status !== 'completed') {
    return (
      <Card>
        <CardHeader title="Feature drift" />
        <CardBody>
          <p className="text-xs text-ink-muted">
            {batch.status === 'failed' ? batch.error_message : 'This batch is still being analysed…'}
          </p>
        </CardBody>
      </Card>
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader
          title="Feature drift"
          description={`${batch.name} against ${batch.baseline_name}. Ticks mark PSI 0.10 and 0.25.`}
        />
        <div className="mt-3 overflow-x-auto border-t border-hairline">
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead>
              <tr className="text-ink-faint">
                {['Column', 'PSI', 'Test', 'Status'].map((h) => (
                  <th key={h} scope="col" className="dw-label px-5 py-2.5 font-medium">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {rows.map((row) => (
                <tr key={row.id} className={cn(row.id === selected?.id && 'bg-pastel-periwinkle/35')}>
                  <td className="px-5 py-2.5">
                    <button
                      type="button"
                      aria-pressed={row.id === selected?.id}
                      onClick={() => setSelectedId(row.id)}
                      className="flex items-center gap-2 text-left text-[13px] text-ink hover:text-signal-cyan focus-visible:outline focus-visible:outline-1 focus-visible:outline-offset-2 focus-visible:outline-signal-cyan"
                    >
                      {row.column_name}
                      <Chip>{row.scope === 'prediction' ? 'prediction' : row.kind}</Chip>
                    </button>
                  </td>
                  <td className="w-[210px] px-5 py-2.5">
                    <div className="flex items-center gap-3">
                      <PsiMeter value={row.psi} tone={healthTone(row.health)} className="flex-1" />
                      <span className="dw-metric w-12 text-right text-ink">{formatNum(row.psi, 3)}</span>
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-5 py-2.5 font-mono text-2xs tabular-nums text-ink-muted">{test(row)}</td>
                  <td className="px-5 py-2.5">
                    <SeverityBadge severity={row.health} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {selected && (
        <ChartCard
          title={selected.column_name}
          description={`Reference vs current · ${summaryLine(selected.reference_summary)} → ${summaryLine(selected.current_summary)}`}
          legend={[
            { label: 'Reference', color: VIZ.reference, shape: 'bar' },
            { label: 'Current', color: VIZ.current, shape: 'bar' },
          ]}
          table={{
            columns: ['Bin', 'Reference', 'Current'],
            rows: selected.distribution.map((b) => [b.label, formatPct(b.reference, 1), formatPct(b.current, 1)]),
          }}
        >
          <DistributionChart bins={selected.distribution} />
        </ChartCard>
      )}

      {selected && (trend.data?.length ?? 0) > 1 && (
        <ChartCard
          title={`${selected.column_name} over time`}
          description="PSI of this column in every batch. Dashed lines mark 0.10 and 0.25."
          table={{
            columns: ['Batch', 'PSI', 'KS', 'Health'],
            rows: (trend.data ?? []).map((p) => [p.name, formatNum(p.psi), formatNum(p.ks_statistic), p.health]),
          }}
        >
          <ColumnTrend points={trend.data ?? []} />
        </ChartCard>
      )}
    </div>
  )
}
