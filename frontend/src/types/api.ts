export interface DatabaseHealth {
  status: 'up' | 'down'
  latency_ms: number | null
  server_version: string | null
  schema_ready: boolean
  error: string | null
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  app: string
  version: string
  environment: string
  time: string
  database: DatabaseHealth
}

export interface OverviewSummary {
  models: number
  reference_datasets: number
  baselines: number
  batches: number
  open_alerts: number
  critical_alerts: number
  last_batch_at: string | null
}

// ---------------------------------------------------------------- Stage 2

export type TaskType = 'classification' | 'regression'
export type HealthState = 'healthy' | 'warning' | 'critical'
export type BatchStatus = 'pending' | 'processing' | 'completed' | 'failed'
export type FeatureKind = 'numeric' | 'categorical' | 'boolean' | 'datetime' | 'text'
export type DriftScope = 'feature' | 'prediction'
export type AlertSeverity = 'info' | 'warning' | 'critical'
export type AlertStatus = 'open' | 'acknowledged' | 'resolved'

export interface ModelCreate {
  name: string
  description?: string | null
  model_version?: string | null
  task_type: TaskType
  prediction_column: string
  probability_column?: string | null
  target_column?: string | null
  timestamp_column?: string | null
  tags?: string[]
}

export interface ModelSummary {
  id: string
  name: string
  description: string | null
  model_version: string | null
  task_type: TaskType
  prediction_column: string
  probability_column: string | null
  target_column: string | null
  timestamp_column: string | null
  is_active: boolean
  tags: string[]
  created_at: string
  dataset_count: number
  baseline_count: number
  batch_count: number
  open_alerts: number
  active_baseline: { id: string; name: string; version: number } | null
  latest_batch: {
    id: string
    name: string
    status: BatchStatus
    health: HealthState | null
    drift_score: number | null
    max_psi: number | null
    created_at: string
  } | null
}

export interface DatasetColumn {
  name: string
  dtype: string
  kind: FeatureKind
  role: 'feature' | 'prediction' | 'probability' | 'target' | 'timestamp' | 'ignored' | string
  null_fraction: number
  unique_count: number
  note: string | null
}

export interface DatasetRead {
  id: string
  model_id: string
  filename: string
  size_bytes: number
  sha256: string
  row_count: number
  column_count: number
  columns: DatasetColumn[]
  created_at: string
}

export interface BaselineCreate {
  dataset_id: string
  name?: string | null
  activate?: boolean
}

export interface BaselineFeature {
  name: string
  kind: FeatureKind
  null_fraction: number | null
  summary: Record<string, unknown>
}

export interface BaselineRead {
  id: string
  model_id: string
  dataset_id: string
  name: string
  version: number
  is_active: boolean
  row_count: number
  config: Record<string, unknown>
  feature_count: number
  prediction_columns: string[]
  performance_profile: Record<string, unknown> | null
  features: BaselineFeature[]
  created_at: string
}

export interface BatchRead {
  id: string
  model_id: string
  baseline_id: string
  name: string
  filename: string
  row_count: number
  labeled_row_count: number
  status: BatchStatus
  error_message: string | null
  window_start: string | null
  window_end: string | null
  health: HealthState | null
  drift_score: number | null
  max_psi: number | null
  prediction_psi: number | null
  drifted_feature_count: number | null
  total_feature_count: number | null
  has_report: boolean
  created_at: string
}

export interface DistributionBin {
  label: string
  reference: number | null
  current: number | null
}

export interface DriftResult {
  id: string
  scope: DriftScope
  column_name: string
  kind: FeatureKind
  psi: number | null
  ks_statistic: number | null
  ks_p_value: number | null
  chi2_p_value: number | null
  drift_detected: boolean
  health: HealthState
  reference_summary: Record<string, unknown>
  current_summary: Record<string, unknown>
  distribution: DistributionBin[]
}

export interface PerformanceRead {
  labeled_rows: number
  accuracy: number | null
  precision: number | null
  recall: number | null
  f1: number | null
  roc_auc: number | null
  rmse: number | null
  mae: number | null
  r2: number | null
  details: {
    baseline?: Record<string, number | null> | null
    delta?: Record<string, number>
    confusion_matrix?: number[][]
    classes?: string[]
  }
}

export interface BatchDetail extends BatchRead {
  baseline_name: string
  baseline_version: number
  drift_results: DriftResult[]
  performance: PerformanceRead | null
}

export interface HistoryPoint {
  batch_id: string
  name: string
  at: string
  health: HealthState | null
  drift_score: number | null
  max_psi: number | null
  prediction_psi: number | null
  drifted_feature_count: number | null
  total_feature_count: number | null
  metrics: Record<string, number | null>
}

export interface AlertRead {
  id: string
  model_id: string
  batch_id: string | null
  severity: AlertSeverity
  status: AlertStatus
  title: string
  message: string
  metric: string | null
  observed_value: number | null
  threshold: number | null
  context: { batch_name?: string; top_features?: { column: string; psi: number }[] }
  created_at: string
  acknowledged_at: string | null
  resolved_at: string | null
}

// ---- Stage 6: rules, comparison, column trends, model edit ------------------

export type AlertMetric =
  | 'max_feature_psi'
  | 'max_feature_ks'
  | 'prediction_psi'
  | 'drifted_feature_ratio'
  | 'accuracy'
  | 'f1'
  | 'roc_auc'
  | 'rmse'
  | 'mae'
  | 'r2'
export type AlertOperator = 'gt' | 'gte' | 'lt' | 'lte'

export interface AlertRuleRead {
  id: string
  model_id: string
  name: string
  metric: AlertMetric
  operator: AlertOperator
  threshold: number
  severity: AlertSeverity
  enabled: boolean
  created_at: string
}

export interface AlertRuleCreate {
  name: string
  metric: AlertMetric
  operator: AlertOperator
  threshold: number
  severity: AlertSeverity
  enabled?: boolean
}

export type AlertRuleUpdate = Partial<Omit<AlertRuleCreate, 'metric'>>

export interface ColumnHistoryPoint {
  batch_id: string
  name: string
  at: string
  psi: number | null
  ks_statistic: number | null
  health: HealthState
}

export interface ColumnChange {
  column_name: string
  scope: DriftScope
  psi_a: number | null
  psi_b: number | null
  delta: number | null
  health_a: HealthState | null
  health_b: HealthState | null
}

export interface BatchComparison {
  a: BatchRead
  b: BatchRead
  columns: ColumnChange[]
  metric_deltas: Record<string, number>
}

export interface ModelUpdate {
  name?: string
  description?: string | null
  model_version?: string | null
  is_active?: boolean
  tags?: string[]
}

export type MitigationCategory = 'data_quality' | 'retrain' | 'recalibrate' | 'encoder' | 'labels' | 'investigate'
export type Urgency = 'none' | 'monitor' | 'schedule' | 'now'

export interface MitigationAction {
  id: string
  priority: number
  category: MitigationCategory
  title: string
  detail: string
  columns: string[]
  evidence: string[]
}

export interface MitigationPlan {
  model_id: string
  batch_id: string | null
  batch_name: string | null
  health: HealthState | null
  urgency: Urgency
  headline: string
  retrain_recommended: boolean
  actions: MitigationAction[]
  sustained: { column: string; consecutive_batches: number }[]
}

export interface RetrainPreview {
  model_id: string
  reference_rows: number
  recent_rows: number
  recent_unlabeled_dropped: number
  total_rows: number
  batches: string[]
  feature_columns: string[]
  target_column: string | null
  weighting: {
    method: 'none' | 'importance'
    domain_auc: number | null
    effective_sample_size: number | null
    min_weight: number | null
    max_weight: number | null
    note: string | null
  }
}

export interface RetrainOptions {
  batches: number
  recentWeight: number
  importance: boolean
}

// ---------------------------------------------------------------- Security & Auth

export type UserRole = 'admin' | 'editor' | 'viewer'
export type ModelVisibility = 'private' | 'team' | 'public'
export type ModelPermission = 'viewer' | 'editor'
export type AuditStatus = 'success' | 'denied' | 'failure'

export interface UserRead {
  id: string
  email: string
  full_name: string | null
  role: UserRole
  is_active: boolean
  last_login_at: string | null
  consent_given_at: string | null
  data_retention_days: number | null
  created_at: string
}

export interface AuthStatusResponse {
  auth_required: boolean
  allow_self_registration: boolean
  authenticated: boolean
  user: UserRead | null
}

export interface APIKeyRead {
  id: string
  name: string
  key_prefix: string
  scopes: string[]
  expires_at: string | null
  last_used_at: string | null
  revoked_at: string | null
  created_at: string
}

export interface APIKeyCreated extends APIKeyRead {
  secret_key: string
}

export interface ModelAccessRead {
  id: string
  model_id: string
  user_id: string
  user_email: string
  permission: ModelPermission
  created_at: string
}

export interface AuditLogRead {
  id: string
  user_id: string | null
  actor_label: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  status: AuditStatus
  ip_address: string | null
  details: Record<string, unknown>
  created_at: string
}

export interface PrivacyExportResponse {
  exported_at: string
  user: UserRead
  owned_models: Array<{
    id: string
    name: string
    task_type: string
    visibility: string
    created_at: string
  }>
  api_keys: APIKeyRead[]
  recent_audit_logs: AuditLogRead[]
}
