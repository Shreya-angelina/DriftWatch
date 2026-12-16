import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import type { HistoryPoint, TaskType } from '@/types/api'

import { axisLine, axisTick, cursorStyle, TooltipRow, TooltipShell, useChartMotion, shortLabel } from './shared'

export const PERFORMANCE_KEYS: Record<TaskType, { key: string; label: string; color: string }[]> = {
  classification: [
    { key: 'accuracy', label: 'Accuracy', color: VIZ.current },
    { key: 'f1', label: 'F1', color: VIZ.accent },
  ],
  regression: [
    { key: 'r2', label: 'R²', color: VIZ.accent },
    { key: 'rmse', label: 'RMSE', color: VIZ.current },
    { key: 'mae', label: 'MAE', color: VIZ.current },
  ],
}

/** The one metric drawn on the chart; the others stay in the tooltip and the data table. */
export const PRIMARY_METRIC: Record<TaskType, string> = { classification: 'f1', regression: 'r2' }

function Tip({ active, payload, task }: { active?: boolean; payload?: { payload: HistoryPoint }[]; task: TaskType }) {
  const point = payload?.[0]?.payload
  if (!active || !point) return null
  return (
    <TooltipShell title={point.name}>
      {PERFORMANCE_KEYS[task].map((m) => (
        <TooltipRow key={m.key} color={m.color} label={m.label} value={formatNum(point.metrics[m.key])} />
      ))}
    </TooltipShell>
  )
}

export function PerformanceTrend({ points, task }: { points: HistoryPoint[]; task: TaskType }) {
  const animate = useChartMotion()
  const keys = PERFORMANCE_KEYS[task].filter((k) => k.key === PRIMARY_METRIC[task])
  const data = points.map((p) => ({ ...p, ...p.metrics }))
  return (
    <div className="h-[260px]" role="img" aria-label="Performance from ground-truth labels per batch">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: 0 }}>
          <CartesianGrid stroke={VIZ.grid} vertical={false} />
          <XAxis dataKey="name" tick={axisTick} tickLine={false} axisLine={axisLine} interval="preserveStartEnd" minTickGap={18} padding={{ left: 14, right: 22 }} tickFormatter={(v: string) => shortLabel(v)} />
          <YAxis
            tick={axisTick}
            tickLine={false}
            axisLine={false}
            width={38}
            domain={task === 'classification' ? [0, 1] : [(min: number) => Math.min(0, Math.floor(min * 10) / 10), 1]}
            tickFormatter={(v: number) => v.toFixed(2)}
          />
          <Tooltip content={<Tip task={task} />} cursor={cursorStyle} />
          {keys.map((m) => (
            <Line
              key={m.key}
              type="monotone"
              dataKey={m.key}
              stroke={m.color}
              strokeWidth={2}
              dot={{ r: 4, fill: m.color, stroke: VIZ.surface, strokeWidth: 2 }}
              activeDot={{ r: 6, fill: m.color, stroke: VIZ.surface, strokeWidth: 2 }}
              connectNulls
              isAnimationActive={animate}
              animationDuration={1500}
              animationEasing="ease-out"
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
