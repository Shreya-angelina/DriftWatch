import type { ReactNode } from 'react'

import { cn } from '@/lib/cn'

export function Chip({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        'inline-flex h-5 items-center rounded-full border border-hairline bg-graphite-raised/90 px-2 font-mono text-2xs text-ink-muted',
        className,
      )}
    >
      {children}
    </span>
  )
}
