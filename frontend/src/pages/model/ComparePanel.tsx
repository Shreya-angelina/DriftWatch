import { ArrowDown, ArrowUp, Minus } from 'lucide-react'
import { useEffect, useState } from 'react'

import { Card, CardHeader } from '@/components/ui/Card'
import { PsiMeter } from '@/components/ui/PsiMeter'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { useCompare } from '@/hooks/useMonitoring'
import { cn } from '@/lib/cn'
import { formatNum } from '@/lib/format'
import { healthTone } from '@/lib/severity'
import type { BatchRead } from '@/types/api'

import { fieldInputClass } from './DialogShell'

const LOWER_IS_BETTER = new Set(['rmse', 'mae', 'drift_score', 'max_psi', 'prediction_psi'])

function Delta({ value, lowerIsBetter = true }: { value: number | null; lowerIsBetter?: boolean }) {
  if (value == null) return <span className="text-ink-faint">—</span>
  if (Math.abs(value) < 0.0005) {
    return (
      <span className="inline-flex items-center gap-1 text-ink-muted">
        <Minus className="h-3 w-3" aria-hidden />
        {formatNum(0)}
      </span>
    )
  }
  const worse = lowerIsBetter ? value > 0 : value < 0
  const Icon = value > 0 ? ArrowUp : ArrowDown
  return (
    <span className={cn('inline-flex items-center gap-1', worse ? 'text-signal-crimson' : 'text-signal-emerald')}>
      <Icon className="h-3 w-3" aria-hidden />
      {value > 0 ? '+' : ''}
      {formatNum(value)}
    </span>
  )
}

export function ComparePanel({ modelId, batches }: { modelId: string; batches: BatchRead[] }) {
  const done = batches.filter((b) => b.status === 'completed')
  // Newest first from the API; default to comparing the latest against the one before it.
  const [a, setA] = useState<string>()
  const [b, setB] = useState<string>()
  useEffect(() => {
    if (done.length >= 2 && !a && !b) {
      setA(done[1].id)
      setB(done[0].id)
    }
  }, [done, a, b])

  const compare = useCompare(modelId, a, b)

  if (done.length < 2) {
    return (
      <Card>
        <CardHeader title="Compare batches" />
        <p className="px-5 pb-5 pt-3 text-xs text-ink-muted">Complete at least two batches to compare them side by side.</p>
      </Card>
    )
  }

  const select = (label: string, value: string | undefined, onChange: (v: string) => void) => (
    <label className="block min-w-[200px] flex-1">
      <span className="dw-label">{label}</span>
      <select className={`${fieldInputClass} mt-1.5`} value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
        {done.map((batch) => (
          <option key={batch.id} value={batch.id}>
            {batch.name}
          </option>
        ))}
      </select>
    </label>
  )

  const data = compare.data
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader title="Compare batches" description="Per-column PSI and headline metrics, side by side." />
        <div className="flex flex-wrap gap-4 px-5 pb-5 pt-4">
          {select('Baseline batch (A)', a, setA)}
          {select('Comparison batch (B)', b, setB)}
        </div>
        {a === b && <p className="px-5 pb-4 text-xs text-signal-amber">Pick two different batches.</p>}
      </Card>

      {compare.isError && (
        <p role="alert" className="text-xs text-signal-crimson">
          {compare.error instanceof Error ? compare.error.message : 'Comparison failed.'}
        </p>
      )}

      {data && (
        <>
          <Card>
            <div className="grid grid-cols-2 gap-6 px-5 py-5 md:grid-cols-4">
              {[
                { key: 'drift_score', label: 'Mean PSI', a: data.a.drift_score, b: data.b.drift_score },
                { key: 'max_psi', label: 'Max PSI', a: data.a.max_psi, b: data.b.max_psi },
                ...Object.entries(data.metric_deltas).map(([k, v]) => ({ key: k, label: k.toUpperCase(), a: null, b: null, delta: v })),
              ].slice(0, 8).map((m) => {
                const delta = 'delta' in m ? m.delta : m.a != null && m.b != null ? m.b - m.a : null
                return (
                  <div key={m.key}>
                    <p className="dw-label">{m.label}</p>
                    <p className="dw-metric mt-1 text-[20px]">
                      <Delta value={delta ?? null} lowerIsBetter={LOWER_IS_BETTER.has(m.key)} />
                    </p>
                    {m.a != null && m.b != null && (
                      <p className="mt-0.5 font-mono text-2xs text-ink-faint">
                        {formatNum(m.a)} → {formatNum(m.b)}
                      </p>
                    )}
                  </div>
                )
              })}
            </div>
          </Card>

          <Card>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[720px] text-left text-xs">
                <thead>
                  <tr className="text-ink-faint">
                    {['Column', `PSI · ${data.a.name}`, `PSI · ${data.b.name}`, 'Change', 'Status'].map((h) => (
                      <th key={h} scope="col" className="dw-label px-5 py-2.5 font-medium">
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {data.columns.map((c) => (
                    <tr key={`${c.scope}:${c.column_name}`}>
                      <td className="px-5 py-2.5 text-[13px] text-ink">
                        {c.column_name}
                        {c.scope === 'prediction' && <span className="ml-2 text-2xs text-ink-faint">prediction</span>}
                      </td>
                      {[
                        { v: c.psi_a, h: c.health_a },
                        { v: c.psi_b, h: c.health_b },
                      ].map((cell, i) => (
                        <td key={i} className="w-[190px] px-5 py-2.5">
                          <div className="flex items-center gap-3">
                            <PsiMeter value={cell.v} tone={healthTone(cell.h)} className="flex-1" />
                            <span className="dw-metric w-12 text-right text-ink">{formatNum(cell.v)}</span>
                          </div>
                        </td>
                      ))}
                      <td className="px-5 py-2.5 font-mono tabular-nums">
                        <Delta value={c.delta} />
                      </td>
                      <td className="px-5 py-2.5">
                        <div className="flex items-center gap-1.5">
                          {c.health_a && <SeverityBadge severity={c.health_a} />}
                          <span className="text-ink-faint">→</span>
                          {c.health_b && <SeverityBadge severity={c.health_b} />}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  )
}
