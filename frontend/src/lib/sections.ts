import { createContext, useContext } from 'react'
import { animate } from 'framer-motion'

export interface SectionDef {
  id: string
  label: string
}

/** The five destinations of the showcase, in scroll order. */
export const SECTIONS: SectionDef[] = [
  { id: 'overview', label: 'Overview' },
  { id: 'models', label: 'Models' },
  { id: 'drift', label: 'Drift Analysis' },
  { id: 'history', label: 'Monitoring History' },
  { id: 'alerts', label: 'Alerts' },
]

export const ActiveSectionContext = createContext<{ active: number; setActive: (n: number) => void }>({
  active: 0,
  setActive: () => undefined,
})

export const useActiveSection = () => useContext(ActiveSectionContext)

/** Eased vertical slide to a section; CSS snapping is paused while it runs. */
export function scrollToSection(id: string, instant = false) {
  const el = document.getElementById(id)
  if (!el) return
  const target = el.getBoundingClientRect().top + window.scrollY
  const root = document.documentElement
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  if (instant || reduced) {
    window.scrollTo(0, target)
    return
  }
  root.classList.add('dw-scrolling')
  animate(window.scrollY, target, {
    duration: Math.min(1.25, 0.55 + Math.abs(target - window.scrollY) / 3200),
    ease: [0.65, 0, 0.35, 1],
    onUpdate: (v) => window.scrollTo(0, v),
    onComplete: () => root.classList.remove('dw-scrolling'),
  })
}
