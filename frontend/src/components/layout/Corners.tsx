import { Link, useLocation, useNavigate } from 'react-router-dom'

import { useState } from 'react'

import { useAuth } from '@/lib/auth'
import { cn } from '@/lib/cn'
import { SECTIONS, scrollToSection, useActiveSection } from '@/lib/sections'

import { Logo } from './Logo'

/** Minimal corner anchors: logo top-left, nav top-right, 01 — 05 counter bottom-left. */
function AccountMenu() {
  const { user, role, signOut } = useAuth()
  const [open, setOpen] = useState(false)
  if (!user) return null
  const item =
    'block w-full rounded-lg px-3 py-2 text-left text-xs text-ink-muted hover:bg-black/[0.04] hover:text-ink'
  return (
    <div className="fixed right-4 top-[68px] z-50 md:right-8 md:top-[76px]">
      <button
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={`Account: ${user.email}`}
        onClick={() => setOpen((v) => !v)}
        className="ml-auto flex h-8 items-center gap-2 rounded-full bg-white/60 pl-1 pr-3 text-2xs text-ink-muted backdrop-blur-md"
      >
        <span className="grid h-6 w-6 place-items-center rounded-full bg-ink text-[10px] font-medium uppercase text-white">
          {user.email[0]}
        </span>
        {role}
      </button>
      {open && (
        <div role="menu" className="dw-card mt-2 w-52 p-1.5" onClick={() => setOpen(false)}>
          <p className="truncate px-3 py-2 text-2xs text-ink-faint">{user.email}</p>
          <Link role="menuitem" to="/account" className={item}>
            Account & password
          </Link>
          {role === 'admin' && (
            <Link role="menuitem" to="/admin" className={item}>
              Users & audit log
            </Link>
          )}
          <button role="menuitem" type="button" className={item} onClick={() => void signOut()}>
            Sign out
          </button>
        </div>
      )}
    </div>
  )
}

export function Corners() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { active } = useActiveSection()
  const onShowcase = pathname === '/'
  const pad = (n: number) => String(n).padStart(2, '0')

  function go(id: string) {
    if (onShowcase) scrollToSection(id)
    else navigate(`/#${id}`)
  }

  return (
    <>
      <Link
        to="/"
        onClick={(e) => {
          if (onShowcase) {
            e.preventDefault()
            scrollToSection('overview')
          }
        }}
        className="fixed left-4 top-4 z-50 rounded-full bg-white/60 px-2 py-1.5 backdrop-blur-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal-cyan md:left-8 md:top-7"
      >
        <Logo />
      </Link>

      <nav aria-label="Primary" className="fixed right-4 top-4 z-50 flex rounded-full bg-white/60 p-0.5 backdrop-blur-md max-w-[calc(100vw-170px)] items-center gap-0.5 overflow-x-auto md:right-8 md:top-6">
        {SECTIONS.map((s, i) => {
          const isActive = onShowcase && active === i
          return (
            <a
              key={s.id}
              href={`/#${s.id}`}
              onClick={(e) => {
                e.preventDefault()
                go(s.id)
              }}
              aria-current={isActive ? 'true' : undefined}
              className={cn(
                'relative whitespace-nowrap rounded-full px-3 py-2 text-xs tracking-tightish transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan',
                isActive ? 'font-medium text-ink' : 'text-ink-muted hover:text-ink',
              )}
            >
              {s.label}
              <span
                aria-hidden
                className={cn(
                  'absolute inset-x-3 bottom-1 h-px origin-left bg-ink transition-transform duration-300',
                  isActive ? 'scale-x-100' : 'scale-x-0',
                )}
              />
            </a>
          )
        })}
      </nav>

      <AccountMenu />

      {onShowcase && (
        <button
          type="button"
          onClick={() => go(SECTIONS[(active + 1) % SECTIONS.length].id)}
          aria-label={`Section ${active + 1} of ${SECTIONS.length}: ${SECTIONS[active].label}. Go to the next section`}
          title="Next section (J). K goes back, 1-5 jump."
          className="group fixed bottom-4 left-4 z-50 flex items-baseline gap-2 rounded-full bg-white/60 px-3 py-1.5 font-mono text-xs backdrop-blur-md focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-signal-cyan md:bottom-7 md:left-8 md:bg-transparent md:p-0 md:backdrop-blur-none"
        >
          <span className="text-[22px] font-medium leading-none tracking-tight text-ink">{pad(active + 1)}</span>
          <span className="text-ink-faint">—</span>
          <span className="text-ink-muted">{pad(SECTIONS.length)}</span>
          <kbd className="ml-2 hidden rounded border border-hairline px-1.5 py-0.5 text-[10px] text-ink-faint opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100 md:inline">
            J / K
          </kbd>
        </button>
      )}
    </>
  )
}

