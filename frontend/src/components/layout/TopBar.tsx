import { motion } from 'framer-motion'
import { Shield } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'

import { StatusDot } from '@/components/ui/StatusDot'
import { useHealth } from '@/hooks/useSystem'
import { useAuth } from '@/lib/auth'
import { cn } from '@/lib/cn'
import { formatMs } from '@/lib/format'
import type { Tone } from '@/lib/tone'

import { Logo } from './Logo'
import { NAV_ITEMS } from './navigation'

function useSystemStatus(): { tone: Tone; label: string } {
  const { data, isPending, isError } = useHealth()
  if (isPending) return { tone: 'neutral', label: 'connecting…' }
  if (isError) return { tone: 'crimson', label: 'offline' }
  if (data.status === 'degraded') return { tone: 'amber', label: 'degraded' }
  return { tone: 'emerald', label: `${formatMs(data.database.latency_ms)} ms` }
}

export function TopBar() {
  const status = useSystemStatus()
  const { user } = useAuth()

  return (
    <header className="pointer-events-none fixed inset-x-0 top-4 z-40 px-4 md:px-8">
      <div className="pointer-events-auto mx-auto flex h-12 max-w-[1200px] items-center justify-between gap-4 rounded-full border border-hairline bg-white/75 px-4 shadow-glass backdrop-blur-xl">
        <Link
          to="/"
          className="rounded-full focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal-cyan"
        >
          <Logo />
        </Link>

        <div className="flex items-center gap-2 sm:gap-3">
          <nav aria-label="Primary" className="flex items-center gap-0.5 sm:gap-1">
            {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  cn(
                    'group relative flex h-8 items-center gap-1.5 rounded-full px-3 text-xs tracking-tightish transition-colors',
                    isActive ? 'font-medium text-ink' : 'text-ink-muted hover:text-ink',
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="topbar-nav-pill"
                        aria-hidden
                        transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                        className="absolute inset-0 -z-10 rounded-full bg-pastel-periwinkle/80 shadow-sm"
                      />
                    )}
                    <Icon
                      className={cn(
                        'h-3.5 w-3.5 transition-colors',
                        isActive ? 'text-signal-cyan' : 'text-ink-faint group-hover:text-ink-muted',
                      )}
                      aria-hidden
                    />
                    <span>{label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>

          <span
            aria-label={`System status: ${status.label}`}
            className="hidden items-center gap-1.5 rounded-full border border-hairline bg-white/80 px-2.5 py-1 font-mono text-2xs text-ink-muted sm:inline-flex"
          >
            <StatusDot tone={status.tone} />
            {status.label}
          </span>

          {user && (
            <Link
              to="/security"
              title="Security & Privacy"
              className="inline-flex h-8 items-center gap-1.5 rounded-full border border-hairline bg-white/80 px-2.5 text-2xs text-ink-muted transition-colors hover:text-ink"
            >
              <Shield className="h-3.5 w-3.5 text-signal-cyan" aria-hidden />
              <span className="hidden md:inline">{user.role}</span>
            </Link>
          )}
        </div>
      </div>
    </header>
  )
}
