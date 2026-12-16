import {
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from 'framer-motion'
import { ArrowDown, Plus } from 'lucide-react'
import { useRef, type MouseEvent } from 'react'

import { Button } from '@/components/ui/Button'
import { useHealth, useOverview } from '@/hooks/useSystem'
import { scrollToSection } from '@/lib/sections'
import { formatInt, timeAgo } from '@/lib/format'

import { Float, MaskedHeading, SectionProgress } from './Section'

const EASE = [0.22, 1, 0.36, 1] as const

export function HeroSection({ onRegister }: { onRegister?: () => void }) {
  const ref = useRef<HTMLElement>(null)
  const reduced = useReducedMotion()
  const overview = useOverview()
  const health = useHealth()
  const s = overview.data

  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end start'] })
  const meshY = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [0, 160])
  const meshY2 = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [0, -90])
  const titleY = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [0, -90])
  const fade = useTransform(scrollYProgress, [0, 0.8], [1, 0])

  // Pointer depth: mesh moves opposite the cursor, foreground follows it slightly.
  const mx = useMotionValue(0)
  const my = useMotionValue(0)
  const bgX = useSpring(useTransform(mx, [-0.5, 0.5], [34, -34]), { stiffness: 120, damping: 24 })
  const bgY = useSpring(useTransform(my, [-0.5, 0.5], [26, -26]), { stiffness: 120, damping: 24 })
  const onMove = (e: MouseEvent<HTMLElement>) => {
    if (reduced) return
    const r = e.currentTarget.getBoundingClientRect()
    mx.set((e.clientX - r.left) / r.width - 0.5)
    my.set((e.clientY - r.top) / r.height - 0.5)
  }

  const stats = [
    { label: 'Models', value: s ? formatInt(s.models) : '—', speed: 0.55 },
    { label: 'Baselines', value: s ? formatInt(s.baselines) : '—', speed: 0.9 },
    { label: 'Batches analysed', value: s ? formatInt(s.batches) : '—', speed: 0.7 },
    { label: 'Open alerts', value: s ? formatInt(s.open_alerts) : '—', speed: 1.1, alert: (s?.critical_alerts ?? 0) > 0 },
  ]

  return (
    <section
      id="overview"
      ref={ref}
      aria-label="Overview"
      onMouseMove={onMove}
      className="relative isolate flex min-h-screen w-[100vw] snap-start flex-col items-center justify-center overflow-x-clip px-6 pb-24 pt-28 text-center"
    >
      <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
        <motion.div style={{ y: meshY, x: bgX }} className="absolute inset-[-12%]">
          <motion.div
            animate={reduced ? undefined : { scale: [1, 1.08, 1], rotate: [0, 6, 0] }}
            transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut' }}
            className="absolute left-[6%] top-[8%] h-[62vh] w-[48vw] rounded-full bg-[#E4D6FF] opacity-80 blur-[110px]"
          />
          <div className="absolute right-[4%] top-[10%] h-[56vh] w-[42vw] rounded-full bg-[#FFDCC6] opacity-75 blur-[120px]" />
        </motion.div>
        <motion.div style={{ y: meshY2, x: bgY }} className="absolute inset-[-12%]">
          <div className="absolute bottom-[4%] left-[30%] h-[46vh] w-[44vw] rounded-full bg-[#CFE9FF] opacity-80 blur-[120px]" />
          <div className="absolute bottom-[18%] right-[18%] h-[28vh] w-[24vw] rounded-full bg-[#FFD3E6] opacity-60 blur-[100px]" />
        </motion.div>
      </div>

      <SectionProgress.Provider value={scrollYProgress}>
      <motion.div style={{ opacity: fade }} className="flex w-full max-w-[1240px] flex-col items-center">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: EASE }}
          className="mb-7 inline-flex items-center gap-2 rounded-full border border-white/80 bg-white/60 px-3.5 py-1.5 font-mono text-2xs text-ink-muted shadow-glass backdrop-blur-xl"
        >
          <span
            className={
              health.isError
                ? 'h-1.5 w-1.5 rounded-full bg-signal-crimson'
                : 'h-1.5 w-1.5 animate-pulse rounded-full bg-signal-emerald'
            }
          />
          {health.isError ? 'API offline' : 'Live model reliability monitoring'}
          {s?.last_batch_at && <span className="text-ink-faint">· last batch {timeAgo(s.last_batch_at)}</span>}
        </motion.div>

        <motion.div style={{ y: titleY }}>
          <MaskedHeading
            as="h1"
            text="Know the moment your models drift."
            className="mx-auto max-w-[15ch] text-[clamp(44px,8.6vw,124px)]"
            lineHeight={0.96}
            delay={0.1}
          />
        </motion.div>

        <motion.p
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.55, ease: EASE }}
          className="mt-7 max-w-xl text-[16px] leading-7 text-ink-muted"
        >
          Freeze a baseline, stream production batches through PSI and KS tests, and get alerted before accuracy falls.
        </motion.p>

        <motion.div
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.7, delay: 0.68, ease: EASE }}
          className="mt-9 flex flex-wrap items-center justify-center gap-3"
        >
          <Button variant="primary" className="h-11 px-6 text-[13px]" onClick={() => scrollToSection('models')}>
            Explore models
            <ArrowDown className="h-3.5 w-3.5" aria-hidden />
          </Button>
          {onRegister && (
            <Button className="h-11 px-6 text-[13px]" onClick={onRegister}>
              <Plus className="h-3.5 w-3.5" aria-hidden />
              Register a model
            </Button>
          )}
        </motion.div>

        <dl className="mt-16 grid w-full max-w-4xl grid-cols-2 gap-3 md:grid-cols-4">
          {stats.map((st, i) => (
            <Float key={st.label} speed={st.speed}>
              <motion.div
                initial={{ opacity: 0, y: 36 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.7, delay: 0.8 + i * 0.09, ease: EASE }}
                whileHover={reduced ? undefined : { y: -4 }}
                className="rounded-2xl border border-white/80 bg-white/55 px-5 py-4 text-left shadow-glass backdrop-blur-2xl"
              >
                <dt className="dw-label">{st.label}</dt>
                <dd className={`dw-metric mt-2 text-[30px] leading-none ${st.alert ? 'text-signal-crimson' : 'text-ink'}`}>
                  {st.value}
                </dd>
              </motion.div>
            </Float>
          ))}
        </dl>
      </motion.div>
      </SectionProgress.Provider>
    </section>
  )
}
