import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'

import { SECTIONS, scrollToSection, useActiveSection } from '@/lib/sections'
import { AlertsSection } from '@/showcase/AlertsSection'
import { DriftSection } from '@/showcase/DriftSection'
import { HeroSection } from '@/showcase/HeroSection'
import { HistorySection } from '@/showcase/HistorySection'
import { ModelsSection } from '@/showcase/ModelsSection'
import { useFocusModel } from '@/showcase/useFocusModel'

import { RegisterModelDialog } from './model/RegisterModelDialog'

export default function ShowcasePage() {
  const focus = useFocusModel()
  const { setActive } = useActiveSection()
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

  // Deep links (/#alerts) from other routes.
  useEffect(() => {
    const id = hash.replace('#', '')
    if (id) requestAnimationFrame(() => scrollToSection(id, true))
  }, [hash])

  return (
    <>
      <HeroSection onRegister={() => setRegistering(true)} />
      <ModelsSection focus={focus} onRegister={() => setRegistering(true)} />
      <DriftSection focus={focus} />
      <HistorySection focus={focus} />
      <AlertsSection />
      <RegisterModelDialog open={registering} onClose={() => setRegistering(false)} />
    </>
  )
}
