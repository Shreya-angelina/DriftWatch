import type {
  AlertRead,
  AlertRuleCreate,
  AlertRuleRead,
  AlertRuleUpdate,
  BatchComparison,
  AppUser,
  AttentionItem,
  AuditEvent,
  MitigationPlan,
  RetrainJob,
  RetrainOverview,
  Role,
  SessionInfo,
  RetrainOptions,
  RetrainPreview,
  ColumnHistoryPoint,
  ModelUpdate,
  AlertSeverity,
  AlertStatus,
  BaselineCreate,
  BaselineRead,
  BatchDetail,
  BatchRead,
  DatasetRead,
  HealthResponse,
  HistoryPoint,
  ModelCreate,
  ModelSummary,
  OverviewSummary,
} from '@/types/api'

const BASE_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '')
const API_PREFIX = '/api/v1'

// The session lives in an HttpOnly cookie the page cannot read. Only the CSRF token (which is
// useless without that cookie) is kept in memory and sent on writes.
let csrfToken: string | null = null
export const setCsrfToken = (token: string | null) => {
  csrfToken = token
}
export const UNAUTHORIZED_EVENT = 'dw:unauthorized'

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown }
}

/** Single fetch wrapper: JSON in/out, FormData passthrough, errors normalised to ApiError. */
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  const method = (init.method ?? 'GET').toUpperCase()
  if (csrfToken && method !== 'GET' && method !== 'HEAD') headers.set('X-CSRF-Token', csrfToken)
  if (typeof init.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${BASE_URL}${API_PREFIX}${path}`, { ...init, headers, credentials: 'include' })
  } catch {
    throw new ApiError(
      0,
      'network_error',
      `Cannot reach the DriftWatch API at ${BASE_URL}. Is the backend running?`,
    )
  }

  if (response.status === 401 && !path.startsWith('/auth/login')) {
    window.dispatchEvent(new Event(UNAUTHORIZED_EVENT)) // session ended: the gate shows sign-in
  }
  if (!response.ok) {
    let envelope: ErrorEnvelope = {}
    try {
      envelope = (await response.json()) as ErrorEnvelope
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(
      response.status,
      envelope.error?.code ?? 'http_error',
      envelope.error?.message ?? `Request failed with status ${response.status}`,
      envelope.error?.details,
    )
  }

  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

const retrainQuery = (o: RetrainOptions) =>
  query({ batches: o.batches, recent_weight: o.recentWeight, importance: String(o.importance) })

export const api = {
  health: () => request<HealthResponse>('/health'),
  overview: () => request<OverviewSummary>('/overview/summary'),

  models: () => request<ModelSummary[]>('/models'),
  model: (id: string) => request<ModelSummary>(`/models/${id}`),
  createModel: (body: ModelCreate) =>
    request<ModelSummary>('/models', { method: 'POST', body: JSON.stringify(body) }),
  deleteModel: (id: string) => request<void>(`/models/${id}`, { method: 'DELETE' }),

  datasets: (modelId: string) => request<DatasetRead[]>(`/models/${modelId}/datasets`),
  uploadDataset: (modelId: string, file: File, ignoreColumns?: string) => {
    const body = new FormData()
    body.set('file', file)
    if (ignoreColumns) body.set('ignore_columns', ignoreColumns)
    return request<DatasetRead>(`/models/${modelId}/datasets`, { method: 'POST', body })
  },
  deleteDataset: (datasetId: string) =>
    request<void>(`/datasets/${datasetId}`, { method: 'DELETE' }),

  baselines: (modelId: string) => request<BaselineRead[]>(`/models/${modelId}/baselines`),
  createBaseline: (modelId: string, body: BaselineCreate) =>
    request<BaselineRead>(`/models/${modelId}/baselines`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),
  activateBaseline: (baselineId: string) =>
    request<BaselineRead>(`/baselines/${baselineId}/activate`, { method: 'POST' }),
  deleteBaseline: (baselineId: string) =>
    request<void>(`/baselines/${baselineId}`, { method: 'DELETE' }),

  batches: (modelId: string) => request<BatchRead[]>(`/models/${modelId}/batches`),
  uploadBatch: (
    modelId: string,
    file: File,
    options: { name?: string; baselineId?: string } = {},
  ) => {
    const body = new FormData()
    body.set('file', file)
    if (options.name) body.set('name', options.name)
    if (options.baselineId) body.set('baseline_id', options.baselineId)
    return request<BatchRead>(`/models/${modelId}/batches`, { method: 'POST', body })
  },
  reprocessBatch: (batchId: string) =>
    request<BatchRead>(`/batches/${batchId}/reprocess`, { method: 'POST' }),
  deleteBatch: (batchId: string) =>
    request<void>(`/batches/${batchId}`, { method: 'DELETE' }),
  batch: (id: string) => request<BatchDetail>(`/batches/${id}`),
  history: (modelId: string) => request<HistoryPoint[]>(`/models/${modelId}/history`),
  reportUrl: (batchId: string) => `${BASE_URL}${API_PREFIX}/batches/${batchId}/report`,

  updateModel: (id: string, body: ModelUpdate) =>
    request<ModelSummary>(`/models/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  alertRules: (modelId: string) => request<AlertRuleRead[]>(`/models/${modelId}/alert-rules`),
  createAlertRule: (modelId: string, body: AlertRuleCreate) =>
    request<AlertRuleRead>(`/models/${modelId}/alert-rules`, { method: 'POST', body: JSON.stringify(body) }),
  updateAlertRule: (id: string, body: AlertRuleUpdate) =>
    request<AlertRuleRead>(`/alert-rules/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteAlertRule: (id: string) => request<void>(`/alert-rules/${id}`, { method: 'DELETE' }),

  columnHistory: (modelId: string, column: string) =>
    request<ColumnHistoryPoint[]>(`/models/${modelId}/columns/${encodeURIComponent(column)}/history`),
  compareBatches: (modelId: string, a: string, b: string) =>
    request<BatchComparison>(`/models/${modelId}/compare${query({ batch_a: a, batch_b: b })}`),

  attention: () => request<AttentionItem[]>('/overview/attention'),
  mitigation: (modelId: string) => request<MitigationPlan>(`/models/${modelId}/mitigation`),
  retrainPreview: (modelId: string, o: RetrainOptions) =>
    request<RetrainPreview>(`/models/${modelId}/retrain-preview${retrainQuery(o)}`),
  retrainDatasetUrl: (modelId: string, o: RetrainOptions) =>
    `${BASE_URL}${API_PREFIX}/models/${modelId}/retrain-dataset${retrainQuery(o)}`,
  retrainJobs: (modelId: string) => request<RetrainOverview>(`/models/${modelId}/retrain-jobs`),
  requestRetrain: (modelId: string, o: RetrainOptions) =>
    request<RetrainJob>(`/models/${modelId}/retrain`, {
      method: 'POST',
      body: JSON.stringify({ batches: o.batches, recent_weight: o.recentWeight, importance: o.importance }),
    }),

  session: () => request<SessionInfo>('/auth/me'),
  login: (email: string, password: string) =>
    request<SessionInfo>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>('/auth/change-password', { method: 'POST', body: JSON.stringify({ current_password, new_password }) }),
  users: () => request<AppUser[]>('/admin/users'),
  createUser: (body: { email: string; password: string; role: Role }) =>
    request<AppUser>('/admin/users', { method: 'POST', body: JSON.stringify(body) }),
  updateUser: (id: string, body: { role?: Role; is_active?: boolean; password?: string }) =>
    request<AppUser>(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  deleteUser: (id: string) => request<void>(`/admin/users/${id}`, { method: 'DELETE' }),
  audit: (limit = 100) => request<AuditEvent[]>(`/admin/audit${query({ limit })}`),

  alerts: (filters: { modelId?: string; status?: AlertStatus; severity?: AlertSeverity } = {}) =>
    request<AlertRead[]>(
      `/alerts${query({ model_id: filters.modelId, status: filters.status, severity: filters.severity, limit: 100 })}`,
    ),
  setAlertStatus: (id: string, status: AlertStatus) =>
    request<AlertRead>(`/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
}
