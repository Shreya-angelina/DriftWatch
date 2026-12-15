import {
  motion,
  useMotionValue,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
} from 'framer-motion'
import { useRef, type MouseEvent, type ReactNode } from 'react'

import { cn } from '@/lib/cn'

const EASE_OUT = [0.22, 1, 0.36, 1] as const

/** Ambient pastel backdrop layers that glide slowly in opposition to page scroll. */
export function ParallaxBackdrop() {
  const prefersReduced = useReducedMotion()
  const { scrollY } = useScroll()
  const slowY = useTransform(scrollY, [0, 1200], [0, prefersReduced ? 0 : -80])
  const counterY = useTransform(scrollY, [0, 1200], [0, prefersReduced ? 0 : 48])

  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <motion.div
        style={{ y: slowY }}
        className="absolute -left-24 -top-28 h-[460px] w-[620px] rounded-full bg-pastel-lavender/45 blur-[90px]"
      />
      <motion.div
        style={{ y: counterY }}
        className="absolute -right-24 top-12 h-[420px] w-[560px] rounded-full bg-pastel-peach/45 blur-[95px]"
      />
      <motion.div
        style={{ y: slowY }}
        className="absolute left-1/3 top-48 h-[360px] w-[480px] rounded-full bg-pastel-sky/35 blur-[100px]"
      />
    </div>
  )
}

/** Clipped upward reveal with subtle motion blur clearing into crisp focus. */
export function MaskedReveal({
  children,
  delay = 0,
  className,
}: {
  children: ReactNode
  delay?: number
  className?: string
}) {
  const prefersReduced = useReducedMotion()
  return (
    <div className={cn('overflow-hidden', className)}>
      <motion.div
        initial={prefersReduced ? { opacity: 1 } : { y: '100%', opacity: 0, filter: 'blur(6px)' }}
        animate={{ y: '0%', opacity: 1, filter: 'blur(0px)' }}
        transition={{ duration: 0.52, delay, ease: EASE_OUT }}
      >
        {children}
      </motion.div>
    </div>
  )
}

/** Scroll-driven vertical parallax wrapper for multi-speed section layering. */
export function ParallaxLayer({
  children,
  range = [-16, 16],
  className,
}: {
  children: ReactNode
  range?: [number, number]
  className?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  const prefersReduced = useReducedMotion()
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ['start end', 'end start'],
  })
  const y = useTransform(scrollYProgress, [0, 1], prefersReduced ? [0, 0] : range)

  return (
    <motion.div ref={ref} style={{ y }} className={className}>
      {children}
    </motion.div>
  )
}

/** Interactive cursor-driven depth card with spring smoothing and gentle elevation. */
export function DepthCard({
  children,
  className,
  intensity = 8,
}: {
  children: ReactNode
  className?: string
  intensity?: number
}) {
  const prefersReduced = useReducedMotion()
  const mx = useMotionValue(0)
  const my = useMotionValue(0)

  const rotateX = useSpring(useTransform(my, [-0.5, 0.5], [intensity, -intensity]), {
    stiffness: 240,
    damping: 26,
  })
  const rotateY = useSpring(useTransform(mx, [-0.5, 0.5], [-intensity, intensity]), {
    stiffness: 240,
    damping: 26,
  })
  const shiftX = useSpring(useTransform(mx, [-0.5, 0.5], [-4, 4]), { stiffness: 240, damping: 26 })
  const shiftY = useSpring(useTransform(my, [-0.5, 0.5], [-4, 4]), { stiffness: 240, damping: 26 })

  function handleMove(event: MouseEvent<HTMLDivElement>) {
    if (prefersReduced) return
    const rect = event.currentTarget.getBoundingClientRect()
    mx.set((event.clientX - rect.left) / rect.width - 0.5)
    my.set((event.clientY - rect.top) / rect.height - 0.5)
  }

  function handleLeave() {
    mx.set(0)
    my.set(0)
  }

  return (
    <motion.div
      onMouseMove={handleMove}
      onMouseLeave={handleLeave}
      style={
        prefersReduced
          ? undefined
          : {
              rotateX,
              rotateY,
              x: shiftX,
              y: shiftY,
              transformPerspective: 900,
            }
      }
      whileHover={prefersReduced ? undefined : { y: -5, transition: { duration: 0.2, ease: EASE_OUT } }}
      whileTap={prefersReduced ? undefined : { scale: 0.985 }}
      className={className}
    >
      {children}
    </motion.div>
  )
}
