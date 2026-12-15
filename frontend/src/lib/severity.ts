import {
  AlertTriangle,
  CheckCircle2,
  Info,
  Loader2,
  OctagonAlert,
  XCircle,
  type LucideIcon,
} from 'lucide-react'

import type { Tone } from '@/lib/tone'
import type { AlertSeverity, BatchStatus, HealthState } from '@/types/api'

export type Severity = HealthState | BatchStatus | AlertSeverity

/** Status is always icon + label + colour, never colour alone. */
export const SEVERITY: Record<Severity, { label: string; tone: Tone; icon: LucideIcon; spin?: boolean }> = {
  healthy: { label: 'Healthy', tone: 'emerald', icon: CheckCircle2 },
  warning: { label: 'Warning', tone: 'amber', icon: AlertTriangle },
  critical: { label: 'Critical', tone: 'crimson', icon: OctagonAlert },
  info: { label: 'Info', tone: 'cyan', icon: Info },
  pending: { label: 'Queued', tone: 'neutral', icon: Loader2, spin: true },
  processing: { label: 'Analysing', tone: 'cyan', icon: Loader2, spin: true },
  completed: { label: 'Completed', tone: 'neutral', icon: CheckCircle2 },
  failed: { label: 'Failed', tone: 'crimson', icon: XCircle },
}

export function healthTone(health: HealthState | null | undefined): Tone {
  return health ? SEVERITY[health].tone : 'neutral'
}

/** Chart colours, validated for high contrast on light glassmorphic surfaces. */
export const VIZ = {
  current: '#4F46E5',
  accent: '#8B5CF6',
  reference: '#94A3B8',
  surface: '#FFFFFF',
  grid: '#ECEAE4',
  axis: '#D4D1CA',
  text: '#18181B',
  textMuted: '#64748B',
} as const
