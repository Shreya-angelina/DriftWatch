import type { ButtonHTMLAttributes } from 'react'

import { cn } from '@/lib/cn'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'ghost'
}

export function Button({ variant = 'ghost', className, type = 'button', ...props }: ButtonProps) {
  return (
    <button
      type={type}
      className={cn(
        'inline-flex h-9 items-center gap-2 rounded-full border px-4 text-xs font-medium tracking-tightish transition-all duration-150',
        'hover:-translate-y-px active:translate-y-0 active:scale-[0.97]',
        'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-signal-cyan',
        'disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50',
        variant === 'primary'
          ? 'border-[#111111] bg-[#111111] text-white shadow-sm hover:bg-[#2a2a2a]'
          : 'border-hairline bg-white/80 text-ink-muted hover:border-hairline-strong hover:bg-white hover:text-ink',
        className,
      )}
      {...props}
    />
  )
}
