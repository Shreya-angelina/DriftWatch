import { useMemo, useState } from 'react'

import { useModels } from '@/hooks/useMonitoring'
import type { ModelSummary } from '@/types/api'

/** The model every analysis section is looking at; defaults to the first one with data. */
export function useFocusModel() {
  const models = useModels()
  const [picked, setPicked] = useState<string>()
  const list = models.data ?? []
  const model = useMemo<ModelSummary | undefined>(
    () =>
      list.find((m) => m.id === picked) ??
      list.find((m) => m.latest_batch && m.active_baseline) ??
      list[0],
    [list, picked],
  )
  return { models, list, model, select: setPicked }
}

export type Focus = ReturnType<typeof useFocusModel>
