import { motion } from 'framer-motion'
import { BarChart3, Table2 } from 'lucide-react'
import { useState, type ReactNode } from 'react'

import { cn } from '@/lib/cn'

import { Card, CardHeader } from './Card'

export interface LegendKey {
  label: string
  color: string
  shape?: 'line' | 'bar'
}

interface ChartCardProps {
  title: string
  description?: string
  legend?: LegendKey[]
  /** Every value the chart shows, reachable without hover. */
  table: { columns: string[]; rows: (string | number)[][] }
  loading?: boolean
  className?: string
  children: ReactNode
}

export function ChartCard({ title, description, legend, table, loading, className, children }: ChartCardProps) {
  const [asTable, setAsTable] = useState(false)
  const Icon = asTable ? BarChart3 : Table2

  return (
    <motion.div
      initial={{ opacity: 0, y: 22, scale: 0.985 }}
      whileInView={{ opacity: 1, y: 0, scale: 1 }}
      viewport={{ once: true, amount: 0.15 }}
      transition={{ type: 'spring', stiffness: 220, damping: 26 }}
    >
      <Card className={className}>
      <CardHeader
        title={title}
        description={description}
        action={
          <button
            type="button"
            onClick={() => setAsTable((v) => !v)}
            aria-label={asTable ? 'Show chart' : 'Show data table'}
            className="flex h-7 w-7 items-center justify-center rounded-md border border-hairline text-ink-muted transition-colors hover:text-ink focus-visible:outline focus-visible:outline-1 focus-visible:outline-signal-cyan"
          >
            <Icon className="h-3.5 w-3.5" aria-hidden />
          </button>
        }
      />
      {legend && legend.length > 1 && !asTable && (
        <ul className="flex flex-wrap gap-x-4 gap-y-1 px-5 pt-3 text-2xs text-ink-muted">
          {legend.map((key) => (
            <li key={key.label} className="flex items-center gap-1.5">
              <span
                aria-hidden
                className={cn(key.shape === 'bar' ? 'h-2 w-2 rounded-[2px]' : 'h-0.5 w-3 rounded-full')}
                style={{ background: key.color }}
              />
              {key.label}
            </li>
          ))}
        </ul>
      )}
      <div className={cn('px-3 pb-4 pt-3 transition-opacity', loading && 'opacity-60')}>
        {asTable ? (
          <div className="max-h-[260px] overflow-auto px-2">
            <table className="w-full text-left text-xs">
              <thead className="text-ink-faint">
                <tr>
                  {table.columns.map((c) => (
                    <th key={c} className="pb-2 pr-4 font-medium">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline font-mono tabular-nums text-ink-muted">
                {table.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((cell, j) => (
                      <td key={j} className="py-1.5 pr-4">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          children
        )}
      </div>
      </Card>
    </motion.div>
  )
}
