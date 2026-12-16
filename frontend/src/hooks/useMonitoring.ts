import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api } from '@/lib/api'
import type {
  AlertRuleCreate,
  AlertRuleUpdate,
  AlertSeverity,
  AlertStatus,
  BaselineCreate,
  BatchRead,
  ModelCreate,
  ModelUpdate,
  RetrainOptions,
} from '@/types/api'

const isBusy = (b: Pick<BatchRead, 'status'>) => b.status === 'pending' || b.status === 'processing'

export function useModels() {
  return useQuery({ queryKey: ['models'], queryFn: api.models, refetchInterval: 20_000 })
}

export function useModel(id: string) {
  return useQuery({ queryKey: ['models', id], queryFn: () => api.model(id), refetchInterval: 20_000 })
}

/** Polls every 2s while any batch is still being analysed, then stops. */
export function useBatches(modelId: string) {
  return useQuery({
    queryKey: ['batches', modelId],
    queryFn: () => api.batches(modelId),
    enabled: Boolean(modelId),
    refetchInterval: (query) => (query.state.data?.some(isBusy) ? 2_000 : false),
  })
}

export function useBatch(id: string | undefined) {
  return useQuery({
    queryKey: ['batch', id],
    queryFn: () => api.batch(id!),
    enabled: Boolean(id),
    refetchInterval: (query) => (query.state.data && isBusy(query.state.data) ? 2_000 : false),
    placeholderData: (previous) => previous, // keep the previous render while reloading
  })
}

export function useHistory(modelId: string) {
  return useQuery({ queryKey: ['history', modelId], queryFn: () => api.history(modelId), enabled: Boolean(modelId) })
}

interface AlertFilters {
  modelId?: string
  status?: AlertStatus
  severity?: AlertSeverity
}

export function useAlerts(filters: AlertFilters = {}) {
  return useQuery({
    queryKey: ['alerts', filters],
    queryFn: () => api.alerts(filters),
    refetchInterval: 20_000,
    placeholderData: (previous) => previous,
  })
}

export function useSetAlertStatus() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: AlertStatus }) =>
      api.setAlertStatus(id, status),
    meta: { success: 'Alert updated.' },
    onSuccess: () => {
      for (const key of ['alerts', 'models', 'overview']) {
        void client.invalidateQueries({ queryKey: [key] })
      }
    },
  })
}

export function useCreateModel() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: ModelCreate) => api.createModel(body),
    meta: { success: 'Model registered.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useDeleteModel() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.deleteModel(id),
    meta: { success: 'Model deleted.' },
    onSuccess: (_, id) => {
      void client.removeQueries({ queryKey: ['models', id] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
      void client.invalidateQueries({ queryKey: ['alerts'] })
    },
  })
}

export function useDatasets(modelId: string) {
  return useQuery({
    queryKey: ['datasets', modelId],
    queryFn: () => api.datasets(modelId),
    enabled: Boolean(modelId),
  })
}

export function useUploadDataset(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ file, ignoreColumns }: { file: File; ignoreColumns?: string }) =>
      api.uploadDataset(modelId, file, ignoreColumns),
    meta: { success: 'Dataset uploaded.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['datasets', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useDeleteDataset(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (datasetId: string) => api.deleteDataset(datasetId),
    meta: { success: 'Dataset deleted.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['datasets', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useBaselines(modelId: string) {
  return useQuery({
    queryKey: ['baselines', modelId],
    queryFn: () => api.baselines(modelId),
    enabled: Boolean(modelId),
  })
}

export function useCreateBaseline(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: BaselineCreate) => api.createBaseline(modelId, body),
    meta: { success: 'Baseline created.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['baselines', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useActivateBaseline(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (baselineId: string) => api.activateBaseline(baselineId),
    meta: { success: 'Baseline activated.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['baselines', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
    },
  })
}

export function useDeleteBaseline(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (baselineId: string) => api.deleteBaseline(baselineId),
    meta: { success: 'Baseline deleted.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['baselines', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useUploadBatch(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ file, name, baselineId }: { file: File; name?: string; baselineId?: string }) =>
      api.uploadBatch(modelId, file, { name, baselineId }),
    meta: { success: 'Batch uploaded. Analysis is running.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['batches', modelId] })
      void client.invalidateQueries({ queryKey: ['history', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
      void client.invalidateQueries({ queryKey: ['alerts'] })
    },
  })
}

export function useReprocessBatch(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (batchId: string) => api.reprocessBatch(batchId),
    meta: { success: 'Batch queued for re-analysis.' },
    onSuccess: (_, batchId) => {
      void client.invalidateQueries({ queryKey: ['batches', modelId] })
      void client.invalidateQueries({ queryKey: ['batch', batchId] })
      void client.invalidateQueries({ queryKey: ['history', modelId] })
      void client.invalidateQueries({ queryKey: ['alerts'] })
    },
  })
}

export function useDeleteBatch(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (batchId: string) => api.deleteBatch(batchId),
    meta: { success: 'Batch deleted.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['batches', modelId] })
      void client.invalidateQueries({ queryKey: ['history', modelId] })
      void client.invalidateQueries({ queryKey: ['models', modelId] })
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
      void client.invalidateQueries({ queryKey: ['alerts'] })
    },
  })
}

// ---- Stage 6 ------------------------------------------------------------------

export function useAlertRules(modelId: string) {
  return useQuery({
    queryKey: ['alert-rules', modelId],
    queryFn: () => api.alertRules(modelId),
    enabled: Boolean(modelId),
  })
}

export function useAlertRuleActions(modelId: string) {
  const client = useQueryClient()
  const done = () => void client.invalidateQueries({ queryKey: ['alert-rules', modelId] })
  return {
    create: useMutation({
      mutationFn: (body: AlertRuleCreate) => api.createAlertRule(modelId, body),
    meta: { success: 'Alert rule created.' },
      onSuccess: done,
    }),
    update: useMutation({
      mutationFn: ({ id, body }: { id: string; body: AlertRuleUpdate }) => api.updateAlertRule(id, body),
    meta: { success: 'Alert rule saved.' },
      onSuccess: done,
    }),
    remove: useMutation({ mutationFn: (id: string) => api.deleteAlertRule(id), onSuccess: done }),
    meta: { success: 'Alert rule deleted.' },
  }
}

export function useColumnHistory(modelId: string, column: string | undefined) {
  return useQuery({
    queryKey: ['column-history', modelId, column],
    queryFn: () => api.columnHistory(modelId, column!),
    enabled: Boolean(modelId && column),
  })
}

export function useCompare(modelId: string, a?: string, b?: string) {
  return useQuery({
    queryKey: ['compare', modelId, a, b],
    queryFn: () => api.compareBatches(modelId, a!, b!),
    enabled: Boolean(modelId && a && b && a !== b),
  })
}

export function useUpdateModel(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: ModelUpdate) => api.updateModel(modelId, body),
    meta: { success: 'Model updated.' },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: ['models'] })
      void client.invalidateQueries({ queryKey: ['overview'] })
    },
  })
}

export function useMitigation(modelId: string) {
  return useQuery({ queryKey: ['mitigation', modelId], queryFn: () => api.mitigation(modelId), enabled: Boolean(modelId) })
}

export function useRetrainPreview(modelId: string, options: RetrainOptions, enabled: boolean) {
  return useQuery({
    queryKey: ['retrain-preview', modelId, options],
    queryFn: () => api.retrainPreview(modelId, options),
    enabled: Boolean(modelId) && enabled,
    retry: false,
    placeholderData: (previous) => previous,
  })
}

export function useAttention() {
  return useQuery({
    queryKey: ['attention'],
    queryFn: api.attention,
    refetchInterval: 30_000,
  })
}

export function useRetrainJobs(modelId: string) {
  return useQuery({
    queryKey: ['retrain-jobs', modelId],
    queryFn: () => api.retrainJobs(modelId),
    enabled: Boolean(modelId),
    refetchInterval: 15_000,
  })
}

export function useRequestRetrain(modelId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (options: RetrainOptions) => api.requestRetrain(modelId, options),
    meta: { success: 'Retrain request sent to your pipeline.' },
    onSettled: () => client.invalidateQueries({ queryKey: ['retrain-jobs', modelId] }),
  })
}
