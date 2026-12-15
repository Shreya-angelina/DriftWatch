import type { ReactNode } from 'react'

interface PageHeaderProps {
  title: string
  description?: string
  actions?: ReactNode
}

export function PageHeader({ title, description, actions }: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-[22px] leading-7 text-ink">{title}</h1>
        {description && <p className="mt-1 max-w-xl text-[13px] text-ink-muted">{description}</p>}
      </div>
      {actions}
    </div>
  )
}
