import { Plus, Trash2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { Card, CardHeader } from '@/components/ui/Card'
import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { useAlertRuleActions, useAlertRules } from '@/hooks/useMonitoring'
import type { AlertMetric, AlertOperator, AlertRuleRead, AlertSeverity, TaskType } from '@/types/api'

import { describeApiError, fieldInputClass } from './DialogShell'

export const METRIC_LABELS: Record<AlertMetric, string> = {
  max_feature_psi: 'Max feature PSI',
  max_feature_ks: 'Max feature KS',
  prediction_psi: 'Prediction PSI',
  drifted_feature_ratio: 'Drifted feature ratio',
  accuracy: 'Accuracy',
  f1: 'F1',
  roc_auc: 'ROC-AUC',
  rmse: 'RMSE',
  mae: 'MAE',
  r2: 'R²',
}
const DRIFT_METRICS: AlertMetric[] = ['max_feature_psi', 'max_feature_ks', 'prediction_psi', 'drifted_feature_ratio']
const PERFORMANCE: Record<TaskType, AlertMetric[]> = {
  classification: ['accuracy', 'f1', 'roc_auc'],
  regression: ['rmse', 'mae', 'r2'],
}
const OPERATORS: { value: AlertOperator; label: string }[] = [
  { value: 'gt', label: '>' },
  { value: 'gte', label: '≥' },
  { value: 'lt', label: '<' },
  { value: 'lte', label: '≤' },
]
const SEVERITIES: AlertSeverity[] = ['info', 'warning', 'critical']

/** Metrics where a drop is bad, so the natural operator is "less than". */
const LOWER_IS_WORSE = new Set<AlertMetric>(['accuracy', 'f1', 'roc_auc', 'r2'])

const small =
  'h-8 rounded-lg border border-hairline bg-white px-2 text-xs text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan'

function RuleRow({ rule, modelId }: { rule: AlertRuleRead; modelId: string }) {
  const { update, remove } = useAlertRuleActions(modelId)
  const [threshold, setThreshold] = useState(String(rule.threshold))
  const busy = update.isPending || remove.isPending

  function commitThreshold() {
    const value = Number(threshold)
    if (!Number.isFinite(value) || value === rule.threshold) {
      setThreshold(String(rule.threshold))
      return
    }
    update.mutate({ id: rule.id, body: { threshold: value } })
  }

  return (
    <tr className={rule.enabled ? undefined : 'opacity-55'}>
      <td className="px-5 py-3">
        <p className="text-[13px] text-ink">{rule.name}</p>
        <p className="mt-0.5 text-2xs text-ink-faint">{METRIC_LABELS[rule.metric]}</p>
      </td>
      <td className="px-3 py-3">
        <div className="flex items-center gap-1.5">
          <select
            aria-label={`Operator for ${rule.name}`}
            className={small}
            value={rule.operator}
            disabled={busy}
            onChange={(e) => update.mutate({ id: rule.id, body: { operator: e.target.value as AlertOperator } })}
          >
            {OPERATORS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
          <input
            aria-label={`Threshold for ${rule.name}`}
            className={`${small} w-20 font-mono tabular-nums`}
            inputMode="decimal"
            value={threshold}
            disabled={busy}
            onChange={(e) => setThreshold(e.target.value)}
            onBlur={commitThreshold}
            onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
          />
        </div>
      </td>
      <td className="px-3 py-3">
        <select
          aria-label={`Severity for ${rule.name}`}
          className={small}
          value={rule.severity}
          disabled={busy}
          onChange={(e) => update.mutate({ id: rule.id, body: { severity: e.target.value as AlertSeverity } })}
        >
          {SEVERITIES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </td>
      <td className="px-3 py-3">
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-ink-muted">
          <input
            type="checkbox"
            className="h-3.5 w-3.5 accent-[#111111]"
            checked={rule.enabled}
            disabled={busy}
            onChange={(e) => update.mutate({ id: rule.id, body: { enabled: e.target.checked } })}
          />
          {rule.enabled ? 'On' : 'Off'}
        </label>
      </td>
      <td className="px-5 py-3 text-right">
        <button
          type="button"
          aria-label={`Delete rule ${rule.name}`}
          disabled={busy}
          onClick={() => remove.mutate(rule.id)}
          className="inline-flex h-8 w-8 items-center justify-center rounded-full border border-hairline text-ink-faint transition-colors hover:border-signal-crimson/40 hover:text-signal-crimson disabled:opacity-50"
        >
          <Trash2 className="h-3.5 w-3.5" aria-hidden />
        </button>
        {(update.isError || remove.isError) && (
          <p role="alert" className="mt-1 text-2xs text-signal-crimson">
            {describeApiError(update.error ?? remove.error)}
          </p>
        )}
      </td>
    </tr>
  )
}

export function AlertRulesPanel({ modelId, task }: { modelId: string; task: TaskType }) {
  const rules = useAlertRules(modelId)
  const { create } = useAlertRuleActions(modelId)
  const metrics = [...DRIFT_METRICS, ...PERFORMANCE[task]]
  const [metric, setMetric] = useState<AlertMetric>('max_feature_psi')
  const [name, setName] = useState('')
  const [operator, setOperator] = useState<AlertOperator>('gt')
  const [threshold, setThreshold] = useState('0.25')
  const [severity, setSeverity] = useState<AlertSeverity>('warning')

  function pickMetric(next: AlertMetric) {
    setMetric(next)
    setOperator(LOWER_IS_WORSE.has(next) ? 'lt' : 'gt')
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const value = Number(threshold)
    if (!Number.isFinite(value)) return
    create.mutate(
      { name: name.trim() || `${METRIC_LABELS[metric]} ${OPERATORS.find((o) => o.value === operator)?.label} ${value}`, metric, operator, threshold: value, severity },
      { onSuccess: () => setName('') },
    )
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader
          title="Alert rules"
          description="Evaluated after every completed batch. A rule that is violated opens one alert."
        />
        <div className="mt-3 overflow-x-auto border-t border-hairline">
          {rules.isPending ? (
            <p className="p-5 text-xs text-ink-muted">Loading rules…</p>
          ) : rules.isError ? (
            <p role="alert" className="p-5 text-xs text-signal-crimson">
              {describeApiError(rules.error)}
            </p>
          ) : rules.data.length === 0 ? (
            <p className="p-5 text-xs text-ink-muted">No rules yet. Add one below to start getting alerts.</p>
          ) : (
            <table className="w-full min-w-[640px] text-left text-xs">
              <thead>
                <tr className="text-ink-faint">
                  {['Rule', 'Fires when', 'Severity', 'Status', ''].map((h) => (
                    <th key={h} scope="col" className="dw-label px-5 py-2.5 font-medium">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {rules.data.map((rule) => (
                  <RuleRow key={rule.id} rule={rule} modelId={modelId} />
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Card>

      <Card>
        <CardHeader title="Add a rule" description="Pick a metric and the condition that should raise an alert." />
        <form onSubmit={submit} className="grid gap-3 px-5 pb-5 pt-4 md:grid-cols-[1.4fr_1.2fr_auto_90px_auto_auto] md:items-end">
          <label className="block">
            <span className="dw-label">Name (optional)</span>
            <input className={`${fieldInputClass} mt-1.5`} value={name} onChange={(e) => setName(e.target.value)} placeholder="Accuracy dropped" maxLength={160} />
          </label>
          <label className="block">
            <span className="dw-label">Metric</span>
            <select className={`${fieldInputClass} mt-1.5`} value={metric} onChange={(e) => pickMetric(e.target.value as AlertMetric)}>
              {metrics.map((m) => (
                <option key={m} value={m}>
                  {METRIC_LABELS[m]}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="dw-label">Is</span>
            <select className={`${fieldInputClass} mt-1.5`} value={operator} onChange={(e) => setOperator(e.target.value as AlertOperator)}>
              {OPERATORS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="dw-label">Threshold</span>
            <input className={`${fieldInputClass} mt-1.5 font-mono`} inputMode="decimal" value={threshold} onChange={(e) => setThreshold(e.target.value)} required />
          </label>
          <label className="block">
            <span className="dw-label">Severity</span>
            <select className={`${fieldInputClass} mt-1.5`} value={severity} onChange={(e) => setSeverity(e.target.value as AlertSeverity)}>
              {SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </label>
          <Button type="submit" variant="primary" disabled={create.isPending} className="h-9">
            <Plus className="h-3.5 w-3.5" aria-hidden />
            {create.isPending ? 'Adding…' : 'Add rule'}
          </Button>
        </form>
        {create.isError && (
          <p role="alert" className="px-5 pb-4 text-xs text-signal-crimson">
            {describeApiError(create.error)}
          </p>
        )}
        <p className="px-5 pb-5 text-2xs text-ink-faint">
          Preview: <SeverityBadge severity={severity} className="ml-1 align-middle" />
        </p>
      </Card>
    </div>
  )
}
