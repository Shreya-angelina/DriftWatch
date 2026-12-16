import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

import { SeverityBadge } from '@/components/ui/SeverityBadge'
import { formatNum } from '@/lib/format'
import { VIZ } from '@/lib/severity'
import type { HistoryPoint } from '@/types/api'

import { axisLine, axisTick, cursorStyle, niceTicks, shortLabel, TooltipRow, TooltipShell, useChartMotion } from './shared'

interface Props {
  points: HistoryPoint[]
  selectedId?: string
  warning: number
  critical: number
  onSelect: (batchId: string) => void
}

interface DotProps {
  cx?: number
  cy?: number
  payload?: HistoryPoint
}

function Tip({ active, payload }: { active?: boolean; payload?: { payload: HistoryPoint }[] }) {
  const point = payload?.[0]?.payload
  if (!active || !point) return null
  return (
    <TooltipShell title={point.name}>
      <TooltipRow color={VIZ.current} label="mean PSI" value={formatNum(point.drift_score)} />
      <TooltipRow color={VIZ.accent} label="max PSI" value={formatNum(point.max_psi)} />
      {point.prediction_psi != null && (
        <TooltipRow color={VIZ.textMuted} label="prediction PSI" value={formatNum(point.prediction_psi)} />
      )}
      <div className="flex items-center justify-between gap-3 pt-1">
        {point.health && <SeverityBadge severity={point.health} />}
        <span className="font-mono text-2xs text-ink-muted">
          {point.drifted_feature_count}/{point.total_feature_count} drifted
        </span>
      </div>
    </TooltipShell>
  )
}

export function DriftTimeline({ points, selectedId, warning, critical, onSelect }: Props) {
  const animate = useChartMotion()
  const dataMax = points.reduce((m, p) => Math.max(m, p.max_psi ?? 0, p.drift_score ?? 0), 0)
  const { top, ticks, format } = niceTicks(dataMax, warning, critical)
  // Dots carry a 2px surface ring; the selected batch gets a larger, brighter one.
  const dot = (color: string) =>
    function Dot({ cx, cy, payload }: DotProps) {
      if (cx == null || cy == null || !payload) return <g key={`empty-${color}`} />
      const selected = payload.batch_id === selectedId
      return (
        <circle
          key={`${color}-${payload.batch_id}`}
          cx={cx}
          cy={cy}
          r={selected ? 6 : 4}
          fill={color}
          stroke={selected ? VIZ.text : VIZ.surface}
          strokeWidth={2}
        />
      )
    }

  return (
    <div className="h-[260px]" role="img" aria-label="Highest feature PSI per batch over time">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart
          data={points}
          margin={{ top: 8, right: 76, bottom: 0, left: 0 }}
          onClick={(e) => {
            const id = (e as { activePayload?: { payload: HistoryPoint }[] } | null)?.activePayload?.[0]?.payload.batch_id
            if (id) onSelect(id)
          }}
        >
          <CartesianGrid stroke={VIZ.grid} vertical={false} />
          <XAxis
            dataKey="name"
            tick={axisTick}
            tickLine={false}
            axisLine={axisLine}
            interval="preserveStartEnd"
            minTickGap={18}
            padding={{ left: 14, right: 22 }}
            tickFormatter={(v: string) => shortLabel(v)}
          />
          <YAxis
            tick={axisTick}
            tickLine={false}
            axisLine={false}
            width={34}
            domain={[0, top]}
            ticks={ticks}
            interval={0}
            tickFormatter={format}
          />
          {[
            { y: warning, label: `warn ${warning}` },
            { y: critical, label: `critical ${critical}` },
          ].map(({ y, label }) => (
            <ReferenceLine
              key={y}
              y={y}
              stroke={VIZ.textMuted}
              strokeWidth={1.5}
              strokeDasharray="6 4"
              label={{ value: label, position: 'right', fill: VIZ.textMuted, fontSize: 10 }}
            />
          ))}
          <Tooltip content={<Tip />} cursor={cursorStyle} />
          <Line
            type="monotone"
            dataKey="max_psi"
            stroke={VIZ.accent}
            strokeWidth={2}
            dot={dot(VIZ.accent)}
            activeDot={{ r: 6, fill: VIZ.accent, stroke: VIZ.surface, strokeWidth: 2 }}
            isAnimationActive={animate}
            animationDuration={1500}
            animationEasing="ease-out"
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
