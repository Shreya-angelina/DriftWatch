import { AnimatePresence, motion } from 'framer-motion'

export interface SectionInfo {
  id: string
  label: string
}

export function SectionProgress({
  current,
  total,
  label,
  onSelect,
  sections,
}: {
  current: number
  total: number
  label: string
  onSelect?: (id: string) => void
  sections?: SectionInfo[]
}) {
  const pad = (n: number) => String(n).padStart(2, '0')

  return (
    <aside
      aria-label="Section progress"
      className="fixed bottom-5 left-5 z-40 hidden items-center gap-3 rounded-full border border-hairline bg-white/80 px-3.5 py-2 shadow-glass backdrop-blur-xl md:flex"
    >
      <div className="flex items-center gap-1.5 font-mono text-2xs tracking-tight text-ink">
        <AnimatePresence mode="wait" initial={false}>
          <motion.span
            key={current}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.2 }}
            className="font-semibold"
          >
            {pad(current)}
          </motion.span>
        </AnimatePresence>
        <span className="text-ink-faint">—</span>
        <span className="text-ink-muted">{pad(total)}</span>
      </div>

      {sections && sections.length > 1 && onSelect && (
        <div className="flex items-center gap-1">
          {sections.map((s, idx) => {
            const active = idx + 1 === current
            return (
              <button
                key={s.id}
                type="button"
                aria-label={`Jump to ${s.label}`}
                onClick={() => onSelect(s.id)}
                className={
                  active
                    ? 'h-1.5 w-5 rounded-full bg-ink transition-all duration-300'
                    : 'h-1.5 w-1.5 rounded-full bg-hairline-strong transition-all duration-300 hover:bg-ink-muted'
                }
              />
            )
          })}
        </div>
      )}

      <span className="border-l border-hairline pl-3 text-2xs font-medium text-ink-muted">{label}</span>
    </aside>
  )
}
