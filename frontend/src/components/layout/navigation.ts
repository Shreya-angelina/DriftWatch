import {
  Activity,
  BellRing,
  Boxes,
  LayoutDashboard,
  LineChart,
  type LucideIcon,
} from 'lucide-react'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  sectionId: string
}

export const NAV_ITEMS: NavItem[] = [
  {
    to: '/#overview',
    label: 'Overview',
    icon: LayoutDashboard,
    sectionId: 'overview',
  },
  {
    to: '/#models',
    label: 'Models',
    icon: Boxes,
    sectionId: 'models',
  },
  {
    to: '/#drift-analysis',
    label: 'Drift Analysis',
    icon: Activity,
    sectionId: 'drift-analysis',
  },
  {
    to: '/#monitoring-history',
    label: 'History',
    icon: LineChart,
    sectionId: 'monitoring-history',
  },
  {
    to: '/#alerts',
    label: 'Alerts',
    icon: BellRing,
    sectionId: 'alerts',
  },
]
