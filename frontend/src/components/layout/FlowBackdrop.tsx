import { motion, useReducedMotion, useScroll, useSpring, useTransform } from 'framer-motion'

/**
 * One fixed pastel mesh behind every route. Its colours cross-fade and drift with the page's scroll
 * position, so sections (and the model page after them) read as one continuous surface instead of
 * separate slides. Same pastel scale as before: lavender, peach, sky, mint, rose.
 */
const STOPS = [0, 0.25, 0.5, 0.75, 1]
const COLORS = [
  ['#E4D6FF', '#FFDCC6', '#CFE9FF'], // overview: lavender / peach / sky
  ['#FFE3D1', '#FFD9E8', '#E9DDFF'], // models: peach / rose / lavender
  ['#E9DDFF', '#FFE3D1', '#D6ECFF'], // drift: lavender / peach / sky
  ['#D6ECFF', '#DDF7E8', '#E9DDFF'], // history: sky / mint / lavender
  ['#FFD9E8', '#E9DDFF', '#FFE3D1'], // alerts: rose / lavender / peach
]

export function FlowBackdrop() {
  const reduced = useReducedMotion()
  const { scrollYProgress } = useScroll()
  const p = useSpring(scrollYProgress, { stiffness: 90, damping: 28, mass: 0.6 })

  const c1 = useTransform(p, STOPS, COLORS.map((c) => c[0]))
  const c2 = useTransform(p, STOPS, COLORS.map((c) => c[1]))
  const c3 = useTransform(p, STOPS, COLORS.map((c) => c[2]))

  // Each blob travels a different distance, so the colours slide past one another.
  const y1 = useTransform(p, [0, 1], reduced ? ['0vh', '0vh'] : ['-4vh', '46vh'])
  const y2 = useTransform(p, [0, 1], reduced ? ['0vh', '0vh'] : ['6vh', '-30vh'])
  const y3 = useTransform(p, [0, 1], reduced ? ['0vh', '0vh'] : ['26vh', '-22vh'])
  const x1 = useTransform(p, STOPS, reduced ? ['0vw', '0vw', '0vw', '0vw', '0vw'] : ['-4vw', '12vw', '-2vw', '16vw', '4vw'])
  const x2 = useTransform(p, STOPS, reduced ? ['0vw', '0vw', '0vw', '0vw', '0vw'] : ['6vw', '-8vw', '10vw', '-10vw', '8vw'])
  const x3 = useTransform(p, STOPS, reduced ? ['0vw', '0vw', '0vw', '0vw', '0vw'] : ['0vw', '8vw', '-12vw', '6vw', '-6vw'])

  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-[#FAFAFA]">
      <motion.div
        style={{ backgroundColor: c1, y: y1, x: x1 }}
        className="absolute left-[2%] top-[4%] h-[58vh] w-[52vw] rounded-full opacity-80 blur-[120px] will-change-transform"
      />
      <motion.div
        style={{ backgroundColor: c2, y: y2, x: x2 }}
        className="absolute right-[0%] top-[12%] h-[52vh] w-[44vw] rounded-full opacity-75 blur-[130px] will-change-transform"
      />
      <motion.div
        style={{ backgroundColor: c3, y: y3, x: x3 }}
        className="absolute bottom-[0%] left-[28%] h-[48vh] w-[46vw] rounded-full opacity-80 blur-[130px] will-change-transform"
      />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_50%_35%,rgba(250,250,250,0)_0%,rgba(250,250,250,0.5)_80%)]" />
    </div>
  )
}
