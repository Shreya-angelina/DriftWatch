import { motion } from 'framer-motion'
import { NavLink } from 'react-router-dom'

import { StatusDot } from '@/components/ui/StatusDot'
import { useHealth } from '@/hooks/useSystem'
import { cn } from '@/lib/cn'
import { formatMs } from '@/lib/format'
import type { Tone } from '@/lib/tone'

import { Logo } from './Logo'
import { NAV_ITEMS } from './navigation'

function useSystemStatus(): { tone: Tone; label: string } {
  const { data, isPending, isError } = useHealth()
  if (isPending) return { tone: 'neutral', label: 'connecting…' }
  if (isError) return { tone: 'crimson', label: 'api offline' }
  if (data.status === 'degraded') return { tone: 'amber', label: 'degraded' }
  return { tone: 'emerald', label: `online · ${formatMs(data.database.latency_ms)} ms` }
}

export function Sidebar() {
  const status = useSystemStatus()

  return (
    <aside className="sticky top-0 hidden h-screen w-[236px] shrink-0 flex-col border-r border-hairline bg-white/55 px-3.5 py-5 backdrop-blur-xl md:flex">
      <div className="px-2 pb-6 pt-1">
        <Logo />
      </div>

      <nav aria-label="Primary" className="flex flex-col gap-1">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              cn(
                'group relative flex h-9 items-center gap-2.5 rounded-full px-3 text-[13px] tracking-tightish transition-colors',
                isActive ? 'font-medium text-ink' : 'text-ink-muted hover:bg-graphite-raised/70 hover:text-ink',
              )
            }
          >
            {({ isActive }) => (
              <>
                {isActive && (
                  <motion.span
                    layoutId="sidebar-nav-pill"
                    aria-hidden
                    transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                    className="absolute inset-0 -z-10 rounded-full bg-pastel-periwinkle/75 shadow-sm"
                  />
                )}
                <Icon
                  className={cn(
                    'h-[15px] w-[15px] transition-colors',
                    isActive ? 'text-signal-cyan' : 'text-ink-faint group-hover:text-ink-muted',
                  )}
                  aria-hidden
                />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mt-auto rounded-xl border border-hairline bg-white/75 px-3.5 py-3 shadow-sm">
        <div className="dw-label">System</div>
        <div className="mt-1.5 flex items-center gap-2 font-mono text-2xs text-ink-muted">
          <StatusDot tone={status.tone} />
          {status.label}
        </div>
      </div>
    </aside>
  )
}
