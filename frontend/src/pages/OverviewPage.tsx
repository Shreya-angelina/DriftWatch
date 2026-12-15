import {
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from 'framer-motion'
import {
  Activity,
  ArrowDown,
  ArrowRight,
  BellRing,
  Boxes,
  LineChart,
  Plus,
  Sparkles,
} from 'lucide-react'
import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { Link } from 'react-router-dom'

import { SectionProgress, type SectionInfo } from '@/components/layout/SectionProgress'
import {
  DepthCard,
  MaskedReveal,
  ParallaxLayer,
} from '@/components/motion/ParallaxPrimitives'
import { Button } from '@/components/ui/Button'
import { useOverview } from '@/hooks/useSystem'
import { formatInt, timeAgo } from '@/lib/format'

import { RegisterModelDialog } from './model/RegisterModelDialog'
import { Pipeline } from './overview/Pipeline'
import { PlatformStatus } from './overview/PlatformStatus'
import { Registry } from './overview/Registry'

const easeOut = [0.22, 1, 0.36, 1] as const

const SECTIONS: SectionInfo[] = [
  { id: 'hero', label: 'Overview' },
  { id: 'capabilities', label: 'Capabilities' },
  { id: 'telemetry', label: 'Telemetry' },
  { id: 'registry', label: 'Registry' },
]

const cardGrid = {
  hidden: {},
  show: { transition: { staggerChildren: 0.08, delayChildren: 0.08 } },
}

const cardItem = {
  hidden: { opacity: 0, y: 24, filter: 'blur(4px)' },
  show: { opacity: 1, y: 0, filter: 'blur(0px)', transition: { duration: 0.45, ease: easeOut } },
}

export default function OverviewPage() {
  const { data: summary } = useOverview()
  const [registering, setRegistering] = useState(false)
  const [activeSection, setActiveSection] = useState(1)
  const prefersReduced = useReducedMotion()

  const heroRef = useRef<HTMLElement>(null)
  const { scrollYProgress: heroScroll } = useScroll({
    target: heroRef,
    offset: ['start start', 'end start'],
  })

  // Staggered vertical separation as user scrolls past the hero
  const meshScrollY = useTransform(heroScroll, [0, 1], prefersReduced ? [0, 0] : [0, 120])
  const titleScrollY = useTransform(heroScroll, [0, 1], prefersReduced ? [0, 0] : [0, -70])
  const floatLeftY = useTransform(heroScroll, [0, 1], prefersReduced ? [0, 0] : [0, -110])
  const floatRightY = useTransform(heroScroll, [0, 1], prefersReduced ? [0, 0] : [0, 65])
  const heroOpacity = useTransform(heroScroll, [0, 0.85], [1, prefersReduced ? 1 : 0.15])

  // Mouse-move depth parallax on hero
  const heroX = useMotionValue(0)
  const heroY = useMotionValue(0)
  const bgX = useSpring(useTransform(heroX, [-0.5, 0.5], [24, -24]), { stiffness: 180, damping: 24 })
  const bgY = useSpring(useTransform(heroY, [-0.5, 0.5], [20, -20]), { stiffness: 180, damping: 24 })
  const fgX = useSpring(useTransform(heroX, [-0.5, 0.5], [-7, 7]), { stiffness: 200, damping: 26 })
  const fgY = useSpring(useTransform(heroY, [-0.5, 0.5], [-6, 6]), { stiffness: 200, damping: 26 })

  function handleHeroMove(event: MouseEvent<HTMLElement>) {
    if (prefersReduced) return
    const rect = event.currentTarget.getBoundingClientRect()
    heroX.set((event.clientX - rect.left) / rect.width - 0.5)
    heroY.set((event.clientY - rect.top) / rect.height - 0.5)
  }

  function handleHeroLeave() {
    heroX.set(0)
    heroY.set(0)
  }

  useEffect(() => {
    const elements = SECTIONS.map((s) => document.getElementById(s.id)).filter(Boolean) as HTMLElement[]
    if (elements.length === 0) return

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const idx = SECTIONS.findIndex((s) => s.id === entry.target.id)
            if (idx !== -1) setActiveSection(idx + 1)
          }
        }
      },
      { threshold: 0.45 },
    )
    elements.forEach((el) => observer.observe(el))
    return () => observer.disconnect()
  }, [])

  function jumpTo(id: string) {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const showcases = [
    {
      title: 'Models',
      metric: summary ? `${formatInt(summary.models)} registered` : 'Model registry',
      description:
        'Manage classification and regression contracts, reference snapshots, and active baselines in one place.',
      to: '/models',
      cta: 'Open models',
      icon: Boxes,
      tint: 'bg-pastel-periwinkle/70 text-signal-cyan',
    },
    {
      title: 'Drift Analysis',
      metric: summary ? `${formatInt(summary.baselines)} baselines` : 'PSI · KS · Chi²',
      description:
        'Compare production batches against frozen baselines with statistical tests and Evidently HTML reports.',
      to: '/models',
      cta: 'Inspect drift',
      icon: Activity,
      tint: 'bg-pastel-lavender/80 text-signal-violet',
    },
    {
      title: 'Monitoring History',
      metric: summary?.last_batch_at
        ? `Last batch ${timeAgo(summary.last_batch_at)}`
        : `${formatInt(summary?.batches ?? 0)} batches`,
      description:
        'Track Mean PSI, Max PSI, and ground-truth model performance across every inference window.',
      to: '/models',
      cta: 'View timelines',
      icon: LineChart,
      tint: 'bg-pastel-sky/80 text-sky-700',
    },
    {
      title: 'Alerts',
      metric: summary
        ? `${formatInt(summary.open_alerts)} open · ${formatInt(summary.critical_alerts)} critical`
        : 'Threshold rules',
      description:
        'Surface warning and critical regressions automatically, acknowledge incidents, and resolve rules.',
      to: '/alerts',
      cta: 'Review alerts',
      icon: BellRing,
      tint: 'bg-pastel-peach/85 text-amber-700',
    },
  ]

  return (
    <div>
      {/* 01 — Full-bleed hero */}
      <section
        id="hero"
        ref={heroRef}
        onMouseMove={handleHeroMove}
        onMouseLeave={handleHeroLeave}
        className="relative flex w-full flex-col items-center justify-center overflow-hidden px-5 pb-14 pt-28 text-center md:px-10 md:pb-16 md:pt-32"
      >
        {/* Full-bleed pastel mesh backdrop */}
        <motion.div
          aria-hidden
          style={prefersReduced ? undefined : { x: bgX, y: bgY }}
          className="pointer-events-none absolute -inset-16 -z-10"
        >
          <motion.div
            style={{ y: meshScrollY }}
            className="h-full w-full"
          >
            <div
              className="h-full w-full"
              style={{
                background:
                  'radial-gradient(640px 360px at 18% 22%, rgba(167, 139, 250, 0.28), transparent 70%), radial-gradient(620px 340px at 84% 26%, rgba(253, 186, 116, 0.28), transparent 70%), radial-gradient(580px 320px at 50% 82%, rgba(125, 211, 252, 0.26), transparent 72%)',
              }}
            />
          </motion.div>
        </motion.div>

        {/* Floating telemetry pills (desktop) gliding at opposing speeds */}
        <motion.div
          aria-hidden
          style={{ y: floatLeftY }}
          className="pointer-events-none absolute left-[7%] top-[28%] hidden rounded-2xl border border-hairline bg-white/80 px-3.5 py-2.5 text-left shadow-glass backdrop-blur-xl lg:block"
        >
          <p className="dw-label">Batch health</p>
          <p className="mt-1 font-mono text-xs font-medium text-signal-emerald">PSI 0.005 · Healthy</p>
        </motion.div>

        <motion.div
          aria-hidden
          style={{ y: floatRightY }}
          className="pointer-events-none absolute bottom-[24%] right-[8%] hidden rounded-2xl border border-hairline bg-white/80 px-3.5 py-2.5 text-left shadow-glass backdrop-blur-xl lg:block"
        >
          <p className="dw-label">Models monitored</p>
          <p className="mt-1 font-mono text-xs font-medium text-ink">
            {summary ? `${formatInt(summary.models)} active · ${formatInt(summary.batches)} batches` : 'PSI · KS · Evidently'}
          </p>
        </motion.div>

        {/* Oversized centered hero typography */}
        <motion.div
          style={prefersReduced ? undefined : { x: fgX, y: fgY }}
          className="mx-auto max-w-4xl"
        >
          <motion.div style={{ y: titleScrollY, opacity: heroOpacity }}>
            <MaskedReveal delay={0.02}>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-white/85 px-3.5 py-1.5 text-2xs font-medium text-ink-muted shadow-sm backdrop-blur-md">
                <Sparkles className="h-3 w-3 text-signal-cyan" aria-hidden />
                AI Reliability &amp; Drift Telemetry
              </span>
            </MaskedReveal>

            <MaskedReveal delay={0.08} className="mt-6">
              <h1 className="mx-auto max-w-3xl text-4xl font-semibold tracking-display text-ink sm:text-5xl md:text-[58px] md:leading-[1.06]">
                Keep every production model calibrated and observable.
              </h1>
            </MaskedReveal>

            <MaskedReveal delay={0.14} className="mt-5">
              <p className="mx-auto max-w-xl text-sm leading-6 text-ink-muted md:text-base">
                Baseline reference datasets, run PSI and Kolmogorov–Smirnov drift tests, monitor
                ground-truth performance, and catch silent regressions before they reach users.
              </p>
            </MaskedReveal>

            <MaskedReveal delay={0.2} className="mt-8">
              <div className="flex flex-wrap items-center justify-center gap-3 pb-1">
                <Button
                  variant="primary"
                  className="h-11 px-6 text-[13px]"
                  onClick={() => setRegistering(true)}
                >
                  <Plus className="h-3.5 w-3.5" aria-hidden />
                  Register model
                </Button>
                <Link
                  to="/models"
                  className="inline-flex h-11 items-center gap-2 rounded-full border border-hairline bg-white/85 px-6 text-[13px] font-medium text-ink shadow-sm transition-all duration-150 hover:-translate-y-px hover:border-hairline-strong hover:bg-white active:translate-y-0 active:scale-[0.97]"
                >
                  Explore models
                  <ArrowRight className="h-3.5 w-3.5 text-ink-muted" aria-hidden />
                </Link>
              </div>
            </MaskedReveal>
          </motion.div>
        </motion.div>

        <button
          type="button"
          onClick={() => jumpTo('capabilities')}
          className="mt-8 inline-flex items-center gap-2 rounded-full border border-hairline bg-white/75 px-3.5 py-1.5 text-2xs font-medium text-ink-muted backdrop-blur-md transition-all hover:border-hairline-strong hover:text-ink"
        >
          <span>Scroll to explore</span>
          <ArrowDown className="h-3 w-3 animate-bounce" aria-hidden />
        </button>
      </section>

      {/* 02 — Full-bleed capabilities showcase */}
      <section
        id="capabilities"
        className="flex w-full items-center border-y border-hairline bg-graphite-raised/60 px-5 py-14 md:px-10 md:py-16"
      >
        <ParallaxLayer range={[24, -24]} className="mx-auto w-full max-w-[1200px]">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="dw-label">02 · Workspace</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-display text-ink md:text-3xl">
                Monitoring capabilities
              </h2>
            </div>
            <Link to="/models" className="text-xs font-medium text-signal-cyan hover:underline">
              Jump to model registry →
            </Link>
          </div>

          <motion.div
            variants={cardGrid}
            initial="hidden"
            whileInView="show"
            viewport={{ once: true, amount: 0.2 }}
            className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4"
          >
            {showcases.map((item) => {
              const Icon = item.icon
              return (
                <motion.div key={item.title} variants={cardItem} className="h-full">
                  <DepthCard intensity={6} className="h-full">
                    <Link
                      to={item.to}
                      className="dw-card group flex h-full flex-col justify-between p-6 transition-shadow duration-200 hover:border-hairline-strong hover:shadow-glass-lg"
                    >
                      <div>
                        <span
                          className={`inline-flex h-10 w-10 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${item.tint}`}
                        >
                          <Icon className="h-4 w-4" aria-hidden />
                        </span>
                        <h3 className="mt-5 text-[16px] font-semibold tracking-display text-ink">
                          {item.title}
                        </h3>
                        <p className="mt-1 font-mono text-2xs text-ink-faint">{item.metric}</p>
                        <p className="mt-3 text-xs leading-5 text-ink-muted">{item.description}</p>
                      </div>

                      <span className="mt-5 inline-flex items-center gap-1 text-xs font-medium text-ink transition-colors group-hover:text-signal-cyan">
                        {item.cta}
                        <ArrowRight
                          className="h-3 w-3 transition-transform duration-200 group-hover:translate-x-0.5"
                          aria-hidden
                        />
                      </span>
                    </Link>
                  </DepthCard>
                </motion.div>
              )
            })}
          </motion.div>
        </ParallaxLayer>
      </section>

      {/* 03 — Platform & pipeline telemetry */}
      <section
        id="telemetry"
        className="flex w-full items-center px-5 py-14 md:px-10 md:py-16"
      >
        <div className="mx-auto w-full max-w-[1200px]">
          <div className="mb-8">
            <p className="dw-label">03 · Live infrastructure</p>
            <h2 className="mt-2 text-2xl font-semibold tracking-display text-ink md:text-3xl">
              Platform health &amp; pipeline
            </h2>
          </div>

          <div className="grid items-start gap-6 lg:grid-cols-2">
            <ParallaxLayer range={[-16, 16]}>
              <PlatformStatus />
            </ParallaxLayer>
            <ParallaxLayer range={[18, -18]}>
              <Pipeline />
            </ParallaxLayer>
          </div>
        </div>
      </section>

      {/* 04 — Live model registry showcase */}
      <section
        id="registry"
        className="flex w-full items-center border-t border-hairline bg-graphite-raised/55 px-5 py-14 md:px-10 md:py-16"
      >
        <ParallaxLayer range={[16, -16]} className="mx-auto w-full max-w-[1200px]">
          <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="dw-label">04 · Production models</p>
              <h2 className="mt-2 text-2xl font-semibold tracking-display text-ink md:text-3xl">
                Model registry snapshot
              </h2>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="primary" onClick={() => setRegistering(true)}>
                <Plus className="h-3.5 w-3.5" aria-hidden />
                Register model
              </Button>
              <Link
                to="/models"
                className="inline-flex h-9 items-center gap-1.5 rounded-full border border-hairline bg-white/85 px-4 text-xs font-medium text-ink transition-all hover:border-hairline-strong hover:bg-white"
              >
                All models
                <ArrowRight className="h-3.5 w-3.5 text-ink-muted" aria-hidden />
              </Link>
            </div>
          </div>

          <Registry />
        </ParallaxLayer>
      </section>

      <SectionProgress
        current={activeSection}
        total={SECTIONS.length}
        label={SECTIONS[activeSection - 1]?.label ?? 'Overview'}
        sections={SECTIONS}
        onSelect={jumpTo}
      />

      <RegisterModelDialog open={registering} onClose={() => setRegistering(false)} />
    </div>
  )
}
