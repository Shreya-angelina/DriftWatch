import type {
  AlertRead,
  AlertRuleCreate,
  AlertRuleRead,
  AlertRuleUpdate,
  BatchComparison,
  MitigationPlan,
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
  ModelAccessRead,
  ModelCreate,
  ModelPermission,
  ModelSummary,
  OverviewSummary,
  APIKeyCreated,
  APIKeyRead,
  AuditLogRead,
  AuthStatusResponse,
  PrivacyExportResponse,
  UserRead,
  UserRole,
} from '@/types/api'

const BASE_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/$/, '')
const API_PREFIX = '/api/v1'
const API_KEY = (import.meta.env.VITE_API_KEY as string | undefined) || undefined
const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

let unauthorizedHandler: (() => void) | null = null
export function setUnauthorizedHandler(handler: (() => void) | null) {
  unauthorizedHandler = handler
}

export function getCsrfToken(): string | undefined {
  if (typeof document === 'undefined') return undefined
  const match = document.cookie.match(/(?:^|;\s*)dw_csrf_token=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : undefined
}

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

/** Single fetch wrapper: JSON in/out, FormData passthrough, CSRF + cookie auth, errors normalised to ApiError. */
export async function request<T>(
  path: string,
  init: RequestInit = {},
  allowRefresh = true,
): Promise<T> {
  const method = (init.method ?? 'GET').toUpperCase()
  const headers = new Headers(init.headers)
  headers.set('Accept', 'application/json')
  if (API_KEY) headers.set('X-API-Key', API_KEY)
  if (MUTATING_METHODS.has(method)) {
    const csrf = getCsrfToken()
    if (csrf && !headers.has('X-CSRF-Token')) headers.set('X-CSRF-Token', csrf)
  }
  if (typeof init.body === 'string' && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  let response: Response
  try {
    response = await fetch(`${BASE_URL}${API_PREFIX}${path}`, {
      ...init,
      credentials: init.credentials ?? 'include',
      headers,
    })
  } catch {
    throw new ApiError(
      0,
      'network_error',
      `Cannot reach the DriftWatch API at ${BASE_URL}. Is the backend running?`,
    )
  }

  if (response.status === 401 && allowRefresh && !path.startsWith('/auth/')) {
    const csrf = getCsrfToken()
    const refreshHeaders = new Headers({ Accept: 'application/json' })
    if (csrf) refreshHeaders.set('X-CSRF-Token', csrf)
    try {
      const refreshed = await fetch(`${BASE_URL}${API_PREFIX}/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: refreshHeaders,
      })
      if (refreshed.ok) {
        return request<T>(path, init, false)
      }
    } catch {
      /* ignore network failure on refresh */
    }
    unauthorizedHandler?.()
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
  reportUrl: (batchId: string) =>
    `${BASE_URL}${API_PREFIX}/batches/${batchId}/report${API_KEY ? `?api_key=${encodeURIComponent(API_KEY)}` : ''}`,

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

  mitigation: (modelId: string) => request<MitigationPlan>(`/models/${modelId}/mitigation`),
  retrainPreview: (modelId: string, o: RetrainOptions) =>
    request<RetrainPreview>(`/models/${modelId}/retrain-preview${retrainQuery(o)}`),
  retrainDatasetUrl: (modelId: string, o: RetrainOptions) =>
    `${BASE_URL}${API_PREFIX}/models/${modelId}/retrain-dataset${retrainQuery(o)}${API_KEY ? `&api_key=${encodeURIComponent(API_KEY)}` : ''}`,

  alerts: (filters: { modelId?: string; status?: AlertStatus; severity?: AlertSeverity } = {}) =>
    request<AlertRead[]>(
      `/alerts${query({ model_id: filters.modelId, status: filters.status, severity: filters.severity, limit: 100 })}`,
    ),
  setAlertStatus: (id: string, status: AlertStatus) =>
    request<AlertRead>(`/alerts/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),

  // Auth, API keys, privacy, and admin
  authStatus: () => request<AuthStatusResponse>('/auth/status'),
  login: (email: string, password: string) =>
    request<UserRead>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email: string, password: string, fullName?: string, consentGiven = true) =>
    request<UserRead>('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password, full_name: fullName || null, consent_given: consentGiven }),
    }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  logoutAll: () => request<void>('/auth/logout-all', { method: 'POST' }),
  changePassword: (currentPassword: string, newPassword: string) =>
    request<void>('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    }),

  apiKeys: () => request<APIKeyRead[]>('/auth/api-keys'),
  createApiKey: (name: string, scopes: string[], expiresInDays?: number) =>
    request<APIKeyCreated>('/auth/api-keys', {
      method: 'POST',
      body: JSON.stringify({ name, scopes, expires_in_days: expiresInDays ?? 90 }),
    }),
  revokeApiKey: (id: string) => request<void>(`/auth/api-keys/${id}`, { method: 'DELETE' }),

  privacyExport: () => request<PrivacyExportResponse>('/privacy/me/export'),
  updatePrivacyPreferences: (body: { consent_given?: boolean; data_retention_days?: number }) =>
    request<UserRead>('/privacy/me/preferences', { method: 'PATCH', body: JSON.stringify(body) }),
  eraseAccount: () => request<void>('/privacy/me', { method: 'DELETE' }),

  auditLogs: (limit = 50) => request<AuditLogRead[]>(`/audit-logs${query({ limit })}`),
  adminUsers: () => request<UserRead[]>('/admin/users'),
  updateAdminUser: (id: string, body: { role?: UserRole; is_active?: boolean }) =>
    request<UserRead>(`/admin/users/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),

  modelAccess: (modelId: string) => request<ModelAccessRead[]>(`/models/${modelId}/access`),
  grantModelAccess: (modelId: string, email: string, permission: ModelPermission) =>
    request<ModelAccessRead>(`/models/${modelId}/access`, {
      method: 'POST',
      body: JSON.stringify({ email, permission }),
    }),
  revokeModelAccess: (modelId: string, userId: string) =>
    request<void>(`/models/${modelId}/access/${userId}`, { method: 'DELETE' }),
}
