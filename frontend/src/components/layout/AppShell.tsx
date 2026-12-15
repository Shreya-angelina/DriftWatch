import { MotionConfig } from 'framer-motion'
import { useEffect, useMemo, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import { ActiveSectionContext } from '@/lib/sections'

import { Corners } from './Corners'
import { FlowBackdrop } from './FlowBackdrop'

export function AppShell() {
  const { pathname } = useLocation()
  const [active, setActive] = useState(0)
  const value = useMemo(() => ({ active, setActive }), [active])
  const showcase = pathname === '/'

  useEffect(() => {
    const root = document.documentElement
    root.classList.toggle('dw-showcase', showcase)
    return () => root.classList.remove('dw-showcase')
  }, [showcase])

  useEffect(() => {
    if (!showcase) window.scrollTo(0, 0)
  }, [pathname, showcase])

  return (
    <MotionConfig reducedMotion="user">
      <ActiveSectionContext.Provider value={value}>
        <div className="relative min-h-screen w-full overflow-x-clip">
          <FlowBackdrop />
          <Corners />
          {showcase ? (
            <Outlet />
          ) : (
            <main className="mx-auto w-full max-w-[1200px] px-5 pb-20 pt-24 md:px-10 md:pt-28">
              <Outlet />
            </main>
          )}
        </div>
      </ActiveSectionContext.Provider>
    </MotionConfig>
  )
}
