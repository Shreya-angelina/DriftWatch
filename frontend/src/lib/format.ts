const integer = new Intl.NumberFormat('en-US')

export function formatInt(value: number): string {
  return integer.format(value)
}

export function formatMs(value: number | null | undefined): string {
  return value == null ? '—' : value.toFixed(1)
}

export function timeAgo(iso: string | null | undefined): string {
  if (!iso) return 'never'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000))
  if (seconds < 60) return `${seconds}s ago`
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  const hours = Math.round(minutes / 60)
  if (hours < 48) return `${hours}h ago`
  return `${Math.round(hours / 24)}d ago`
}

export function formatNum(value: number | null | undefined, digits = 3): string {
  return value == null ? '—' : value.toFixed(digits)
}

export function formatPValue(value: number | null | undefined): string {
  if (value == null) return '—'
  return value < 0.001 ? value.toExponential(1) : value.toFixed(3)
}

export function formatPct(value: number | null | undefined, digits = 0): string {
  return value == null ? '—' : `${(value * 100).toFixed(digits)}%`
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}
