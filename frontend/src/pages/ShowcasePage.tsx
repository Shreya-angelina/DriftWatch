import { useEffect, useRef, useState } from 'react'
import { useLocation } from 'react-router-dom'

import { SECTIONS, scrollToSection, useActiveSection } from '@/lib/sections'
import { AlertsSection } from '@/showcase/AlertsSection'
import { DriftSection } from '@/showcase/DriftSection'
import { HeroSection } from '@/showcase/HeroSection'
import { HistorySection } from '@/showcase/HistorySection'
import { ModelsSection } from '@/showcase/ModelsSection'
import { useFocusModel } from '@/showcase/useFocusModel'

import { useAuth } from '@/lib/auth'
import { RegisterModelDialog } from './model/RegisterModelDialog'

export default function ShowcasePage() {
  const canEdit = useAuth().can('editor')
  const focus = useFocusModel()
  const { active, setActive } = useActiveSection()
  const activeRef = useRef(active)
  activeRef.current = active
  const { hash } = useLocation()
  const [registering, setRegistering] = useState(false)

  // Track the section crossing the viewport's midline for the 01 — 05 counter.
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        for (const e of entries) {
          if (e.isIntersecting) setActive(SECTIONS.findIndex((s) => s.id === e.target.id))
        }
      },
      { rootMargin: '-50% 0px -50% 0px' },
    )
    SECTIONS.forEach((s) => {
      const el = document.getElementById(s.id)
      if (el) observer.observe(el)
    })
    return () => observer.disconnect()
  }, [setActive])

  // Keyboard: J / K (or Alt+Down / Alt+Up) move between sections, 1-5 jump. Native arrow-key
  // scrolling is left alone, and nothing fires while typing or while a dialog is open.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey) return
      const el = e.target as HTMLElement | null
      if (el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName))) return
      if (document.querySelector('[role="dialog"], [aria-modal="true"]')) return
      const go = (i: number) => {
        const target = SECTIONS[Math.min(Math.max(i, 0), SECTIONS.length - 1)]
        e.preventDefault()
        scrollToSection(target.id)
      }
      if ((e.key === 'j' || e.key === 'J') && !e.altKey) return go(activeRef.current + 1)
      if ((e.key === 'k' || e.key === 'K') && !e.altKey) return go(activeRef.current - 1)
      if (e.altKey && e.key === 'ArrowDown') return go(activeRef.current + 1)
      if (e.altKey && e.key === 'ArrowUp') return go(activeRef.current - 1)
      if (!e.altKey && /^[1-5]$/.test(e.key)) return go(Number(e.key) - 1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  // Deep links (/#alerts) from other routes.
  useEffect(() => {
    const id = hash.replace('#', '')
    if (id) requestAnimationFrame(() => scrollToSection(id, true))
  }, [hash])

  return (
    <>
      <HeroSection onRegister={canEdit ? () => setRegistering(true) : undefined} />
      <ModelsSection focus={focus} onRegister={canEdit ? () => setRegistering(true) : undefined} />
      <DriftSection focus={focus} />
      <HistorySection focus={focus} />
      <AlertsSection />
      <RegisterModelDialog open={registering} onClose={() => setRegistering(false)} />
    </>
  )
}
