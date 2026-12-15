import { afterEach, describe, expect, it, vi } from 'vitest'

import { formatNum, formatPct, formatPValue, timeAgo } from './format'

describe('format', () => {
  it('renders missing values as an em dash', () => {
    expect(formatNum(null)).toBe('—')
    expect(formatPct(undefined)).toBe('—')
    expect(formatPValue(null)).toBe('—')
  })

  it('formats numbers, percentages and p-values', () => {
    expect(formatNum(0.78412)).toBe('0.784')
    expect(formatNum(1.5, 1)).toBe('1.5')
    expect(formatPct(0.256, 1)).toBe('25.6%')
    expect(formatPValue(0.0412)).toBe('0.041')
    expect(formatPValue(4.5e-161)).toBe('4.5e-161')
  })
})

describe('timeAgo', () => {
  afterEach(() => vi.useRealTimers())

  it('picks a sensible unit', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-01-10T12:00:00Z'))
    expect(timeAgo(null)).toBe('never')
    expect(timeAgo('2026-01-10T11:59:30Z')).toBe('30s ago')
    expect(timeAgo('2026-01-10T11:15:00Z')).toBe('45m ago')
    expect(timeAgo('2026-01-10T06:00:00Z')).toBe('6h ago')
    expect(timeAgo('2026-01-05T12:00:00Z')).toBe('5d ago')
  })
})
