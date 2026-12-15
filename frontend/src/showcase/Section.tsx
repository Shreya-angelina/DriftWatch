import {
  motion,
  motionValue,
  useReducedMotion,
  useScroll,
  useTransform,
  type MotionValue,
} from 'framer-motion'
import { createContext, useContext, useRef, type ReactNode } from 'react'

import { cn } from '@/lib/cn'
import { SECTIONS, scrollToSection } from '@/lib/sections'

const EASE = [0.22, 1, 0.36, 1] as const

const ZERO = motionValue(0)
export const SectionProgress = createContext<MotionValue<number>>(ZERO)

interface SectionProps {
  id: string
  number: string
  label: string
  title: string
  lead?: string
  actions?: ReactNode
  children: ReactNode
  className?: string
}

/**
 * One full-viewport slide. Scroll progress through the section drives four layers at different
 * speeds: mesh background (slow), outline ring (counter), heading (medium) and cards (see Float).
 */
export function Section({ id, number, label, title, lead, actions, children, className }: SectionProps) {
  const ref = useRef<HTMLElement>(null)
  const reduced = useReducedMotion()
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start end', 'end start'] })

  const scale = useTransform(scrollYProgress, [0, 0.25, 0.75, 1], reduced ? [1, 1, 1, 1] : [0.94, 1, 1, 0.94])
  const ringY = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [140, -140])
  const headY = useTransform(scrollYProgress, [0, 1], reduced ? [0, 0] : [70, -70])
  const fade = useTransform(scrollYProgress, [0, 0.22, 0.78, 1], [0, 1, 1, 0])

  return (
    <section
      id={id}
      ref={ref}
      aria-label={label}
      className="relative isolate -mt-[6vh] flex min-h-screen w-[100vw] snap-start items-center overflow-x-clip py-28 first:mt-0"
    >
      <div aria-hidden className="pointer-events-none absolute inset-0 -z-10">
        <motion.div
          style={{ y: ringY }}
          className="absolute -right-[12vw] top-[12%] h-[56vw] w-[56vw] max-h-[780px] max-w-[780px] rounded-full border border-black/[0.05]"
        />
      </div>

      <SectionProgress.Provider value={scrollYProgress}>
        <motion.div style={{ opacity: fade, scale }} className={cn('mx-auto w-full max-w-[1240px] px-6 md:px-12', className)}>
          <motion.header style={{ y: headY }} className="mb-10 flex flex-wrap items-end justify-between gap-6">
            <div>
              <p className="mb-4 flex items-center gap-3 font-mono text-2xs uppercase tracking-[0.16em] text-ink-muted">
                <span className="text-ink">{number}</span>
                <span className="h-px w-8 bg-ink/30" />
                {label}
              </p>
              <MaskedHeading text={title} className="text-[clamp(34px,5.4vw,72px)]" />
              {lead && (
                <motion.p
                  initial={{ opacity: 0, y: 18 }}
                  whileInView={{ opacity: 1, y: 0 }}
                  viewport={{ amount: 0.8 }}
                  transition={{ duration: 0.6, delay: 0.3, ease: EASE }}
                  className="mt-4 max-w-xl text-[15px] leading-6 text-ink-muted"
                >
                  {lead}
                </motion.p>
              )}
            </div>
            {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
          </motion.header>
          {children}
          <NextCue id={id} />
        </motion.div>
      </SectionProgress.Provider>
    </section>
  )
}

/** Heading whose words rise out of a clipping mask; replays each time the section re-enters. */
export function MaskedHeading({
  text,
  className,
  as = 'h2',
  delay = 0,
  lineHeight = 1.02,
}: {
  text: string
  className?: string
  as?: 'h1' | 'h2'
  delay?: number
  lineHeight?: number
}) {
  const reduced = useReducedMotion()
  const words = text.split(' ')
  const Tag = as === 'h1' ? motion.h1 : motion.h2
  // The heading itself (not the clipped, translated words) is what gets observed.
  return (
    <Tag
      aria-label={text}
      initial={reduced ? 'show' : 'hidden'}
      whileInView="show"
      viewport={{ amount: 0.35 }}
      transition={{ staggerChildren: 0.07, delayChildren: delay }}
      style={{ lineHeight }}
      className={cn('font-semibold tracking-hero text-ink', className)}
    >
      {words.map((word, i) => (
        <span key={i} aria-hidden className="inline-block overflow-hidden pb-[0.14em] align-top">
          <motion.span
            className="inline-block"
            variants={{ hidden: { y: '115%', rotate: 3 }, show: { y: '0%', rotate: 0 } }}
            transition={{ duration: 0.8, ease: EASE }}
          >
            {word}
            {i < words.length - 1 ? '\u00A0' : ''}
          </motion.span>
        </span>
      ))}
    </Tag>
  )
}

/** Moves its children vertically against the section's scroll at its own speed (staggered depth). */
export function Float({ speed = 1, children, className }: { speed?: number; children: ReactNode; className?: string }) {
  const progress = useContext(SectionProgress)
  const reduced = useReducedMotion()
  const y = useTransform(progress, [0, 1], reduced ? [0, 0] : [speed * 70, speed * -70])
  return (
    <motion.div style={{ y }} className={className}>
      {children}
    </motion.div>
  )
}

/** Closes a section with a pointer to the next one, so the page reads as one continuous flow. */
function NextCue({ id }: { id: string }) {
  const index = SECTIONS.findIndex((s) => s.id === id)
  const next = SECTIONS[index + 1]
  const target = next ?? SECTIONS[0]
  return (
    <div className="mt-16 flex justify-center">
      <button
        type="button"
        onClick={() => scrollToSection(target.id)}
        className="group flex items-center gap-3 rounded-full border border-white/80 bg-white/55 py-2 pl-5 pr-2 text-xs text-ink-muted shadow-glass backdrop-blur-xl transition-colors hover:text-ink focus-visible:outline focus-visible:outline-2 focus-visible:outline-signal-cyan"
      >
        <span>
          {next ? 'Next' : 'Back to'} <span className="text-ink">{target.label}</span>
        </span>
        <motion.span
          aria-hidden
          animate={{ y: next ? [0, 3, 0] : [0, -3, 0] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: 'easeInOut' }}
          className="flex h-7 w-7 items-center justify-center rounded-full bg-[#111111] text-white"
        >
          {next ? '↓' : '↑'}
        </motion.span>
      </button>
    </div>
  )
}
