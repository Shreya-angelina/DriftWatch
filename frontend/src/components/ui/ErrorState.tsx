import { AlertTriangle, RotateCw } from 'lucide-react'

import { Button } from './Button'

interface ErrorStateProps {
  title?: string
  message: string
  onRetry?: () => void
}

export function ErrorState({ title = 'Something went wrong', message, onRetry }: ErrorStateProps) {
  return (
    <div role="alert" className="flex items-start gap-3 px-5 py-5">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-signal-crimson" aria-hidden />
      <div className="min-w-0 flex-1">
        <p className="text-[13px] text-ink">{title}</p>
        <p className="mt-1 text-xs leading-5 text-ink-muted">{message}</p>
        {onRetry && (
          <Button className="mt-3" onClick={onRetry}>
            <RotateCw className="h-3 w-3" aria-hidden />
            Retry
          </Button>
        )}
      </div>
    </div>
  )
}
