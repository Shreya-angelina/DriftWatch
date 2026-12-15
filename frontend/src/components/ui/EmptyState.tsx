import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

interface EmptyStateProps {
  icon: LucideIcon
  title: string
  children?: ReactNode
  action?: ReactNode
}

export function EmptyState({ icon: Icon, title, children, action }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <span className="flex h-11 w-11 items-center justify-center rounded-2xl border border-hairline bg-pastel-periwinkle/45">
        <Icon className="h-[18px] w-[18px] text-ink-muted" aria-hidden />
      </span>
      <p className="mt-4 text-[14px] text-ink">{title}</p>
      {children && <div className="mt-1.5 max-w-md text-xs leading-5 text-ink-muted">{children}</div>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
