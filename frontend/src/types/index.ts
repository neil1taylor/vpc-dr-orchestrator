export type DRTier = "essential" | "business" | "critical" | "always_on";
export type RecoveryStatus = "pending" | "running" | "completed" | "failed";

export interface Application {
  id: string;
  name: string;
  description: string;
  tier: DRTier;
  status: string;
  source_region: string;
  target_region: string;
  account_id: string;
  confidence_score: number;
}

export interface ApplicationCreate {
  name: string;
  description?: string;
  tier: DRTier;
  source_region: string;
  target_region: string;
  account_id: string;
}

export interface ApplicationUpdate {
  name?: string;
  description?: string;
  tier?: DRTier;
  target_region?: string;
}

export interface Resource {
  id: string;
  crn: string;
  name: string;
  resource_type: string;
  region: string;
  vpc_id: string;
  status: string;
  application_id: string | null;
  account_id: string;
}

export interface ResourceAssignRequest {
  resource_ids: string[];
}

export interface DiscoveryScan {
  scan_id: string;
  status: string;
  account_id?: string;
  resources_found: number;
  resources: Resource[];
}

export interface RecoveryEvent {
  id: string;
  application_id: string;
  event_type: string;
  status: RecoveryStatus;
  progress_pct: number;
  narrative: string;
  error_message: string | null;
  created_at: string | null;
}

export interface RecoveryRequest {
  application_id: string;
  event_type: string;
  target_region: string;
}

export interface RecoveryListResponse {
  items: RecoveryEvent[];
  total: number;
}

export interface ReplicationStatus {
  application_id: string;
  application_name: string;
  status: string;
  last_snapshot_at: string | null;
  next_snapshot_at: string | null;
  rpo_target_hours: number;
  rpo_actual_hours: number | null;
}

export interface ReplicationSchedule {
  id: string;
  application_id: string;
  status: string;
  rpo_target_hours: number;
  snapshot_interval_hours: number;
  last_snapshot_at: string | null;
  next_snapshot_at: string | null;
  target_region: string;
}

export interface SnapshotRecord {
  id: string;
  resource_id: string;
  snapshot_crn: string;
  status: string;
  region: string;
  size_gb: number;
  captured_at: string | null;
  copied_to_region: string | null;
}

export interface DashboardSummary {
  total_applications: number;
  protected_applications: number;
  at_risk_applications: number;
  average_confidence: number;
  active_alerts: number;
  upcoming_tests: number;
  estimated_monthly_cost: number;
}

export interface ComplianceReport {
  application_name: string;
  tier: string;
  rpo_target: string;
  rpo_actual: string;
  rto_target: string;
  last_test_date: string | null;
  compliant: boolean;
}

export interface Alert {
  id: string;
  application_id: string | null;
  severity: string;
  title: string;
  message: string;
  status: string;
}

export interface AccountConnection {
  id: string;
  name: string;
  ibm_cloud_account_id: string;
  status: string;
}

export interface Region {
  name: string;
  display_name: string;
  status: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface CostLineItem {
  description: string;
  monthly: number;
}

export interface CostBreakdown {
  snapshot_storage?: CostLineItem;
  cross_region_transfer?: CostLineItem;
  standby_infrastructure?: CostLineItem;
  standby_volumes?: CostLineItem;
}

export interface CostEstimate {
  application_id: string;
  application_name: string;
  tier: string;
  breakdown: CostBreakdown;
  total_monthly: number;
  currency: string;
}

export interface TierCostComparison {
  tier: string;
  total_monthly: number;
  is_current: boolean;
}

export interface CostSummaryResponse {
  total_monthly: number;
  application_costs: CostEstimate[];
  currency: string;
}

export interface GroupingSuggestion {
  name: string;
  confidence: number;
  resources: Resource[];
  resource_ids: string[];
  reasoning: string;
  detected_roles: string[];
}

export interface GroupingSuggestionsResponse {
  suggestions: GroupingSuggestion[];
  workloads: {
    resource_id: string;
    resource_name: string;
    workload_type: string;
    confidence: number;
    indicators: string[];
  }[];
  total_resources: number;
}

export interface NotificationConfig {
  emails: string[];
}

export type RunbookStepAction =
  | "dns_update"
  | "lb_activate"
  | "health_check"
  | "script"
  | "wait"
  | "approval_gate"
  | "notification";

export type RunbookStepCategory =
  | "networking"
  | "validation"
  | "recovery"
  | "notification"
  | "control";

export interface RunbookStep {
  id: string;
  name: string;
  action: RunbookStepAction;
  description: string;
  category: RunbookStepCategory;
  params_schema_json: string;
  is_builtin: boolean;
  account_id: string | null;
}

export interface Runbook {
  id: string;
  application_id: string;
  name: string;
  description: string;
  steps_json: string;
  is_default: boolean;
}

export interface RunbookStepEntry {
  step_id: string;
  name: string;
  action: RunbookStepAction;
  order: number;
  params: Record<string, unknown>;
}

export interface RunbookCreate {
  application_id: string;
  name: string;
  description?: string;
  steps_json?: string;
  is_default?: boolean;
}

export interface RunbookUpdate {
  name?: string;
  description?: string;
  steps_json?: string;
  is_default?: boolean;
}

export type RunbookExecutionStatus = "running" | "completed" | "failed" | "cancelled";

export interface RunbookExecution {
  id: string;
  runbook_id: string;
  recovery_event_id: string | null;
  status: RunbookExecutionStatus;
  current_step: number;
  total_steps: number;
  execution_log_json: string;
  started_at: string | null;
  completed_at: string | null;
}

// --- Phase 2 Types ---

export type AgentStatus = "online" | "degraded" | "offline";

export interface DRAgent {
  id: string;
  name: string;
  vsi_id: string;
  region: string;
  vpc_id: string;
  status: AgentStatus;
  last_heartbeat: string | null;
  version: string;
  application_id: string | null;
}

export interface SnapshotMetrics {
  total_snapshots: number;
  success_rate: number;
  snapshots_today: number;
  snapshots_this_week: number;
  daily_counts: { date: string; count: number }[];
}

export interface StorageMetrics {
  total_gb: number;
  capacity_gb: number;
  trend: "increasing" | "stable" | "decreasing";
  application_breakdown: {
    application_id: string;
    application_name: string;
    storage_gb: number;
  }[];
}

export type SystemEventType = "recovery" | "snapshot" | "alert" | "drift" | "agent";

export interface SystemEvent {
  id: string;
  type: SystemEventType;
  description: string;
  status: string;
  timestamp: string;
  application_id: string | null;
  application_name: string | null;
}

export interface CostRecommendation {
  id: string;
  title: string;
  description: string;
  estimated_savings_monthly: number;
  category: string;
  priority: "high" | "medium" | "low";
  action_label: string;
}

export interface K8sCluster {
  id: string;
  name: string;
  cluster_type: "iks" | "roks";
  region: string;
  status: string;
  worker_count: number;
  backup_status: "protected" | "unprotected" | "in_progress";
  last_backup_at: string | null;
}

export interface K8sBackupRecord {
  id: string;
  cluster_id: string;
  cluster_name: string;
  status: string;
  started_at: string;
  completed_at: string | null;
  size_gb: number;
  namespaces: string[];
}

export type DrillStatus =
  | "pending"
  | "running"
  | "verifying"
  | "cutting_back"
  | "completed"
  | "failed";

export interface DrillResult {
  id: string;
  application_id: string;
  status: DrillStatus;
  started_at: string;
  completed_at: string | null;
  dns_cutover_time_seconds: number | null;
  service_verification_passed: boolean | null;
  cutback_time_seconds: number | null;
  total_duration_seconds: number | null;
  issues: string[];
}

export interface DRTest {
  id: string;
  application_id: string;
  application_name: string;
  test_type: "sandbox" | "drill";
  status: RecoveryStatus;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  result_summary: string | null;
}

export interface TestSchedule {
  id: string;
  application_id: string;
  application_name: string;
  frequency: "daily" | "weekly" | "monthly" | "quarterly";
  next_run_at: string;
  last_run_at: string | null;
  enabled: boolean;
}

export interface ExecutiveReportData {
  overall_readiness: number;
  total_applications: number;
  protected_count: number;
  at_risk_count: number;
  average_confidence: number;
  total_tests_run: number;
  tests_passed: number;
  mean_rto_hours: number;
  mean_rpo_hours: number;
}

export interface ComplianceEntry {
  application_name: string;
  tier: string;
  rpo_target: string;
  rpo_actual: string;
  rpo_compliant: boolean;
  rto_target: string;
  rto_actual: string | null;
  rto_compliant: boolean;
  last_test_date: string | null;
  test_evidence: string | null;
}

export interface CostTrend {
  month: string;
  amount: number;
}

// --- Phase 3 Types ---

export interface Tenant {
  id: string;
  name: string;
  slug: string;
  tenant_type: "direct" | "msp_parent" | "msp_child";
  parent_id: string | null;
  max_applications: number | null;
  max_accounts: number | null;
  status: "active" | "suspended" | "deleted";
  created_at: string;
}

export interface TenantStats {
  tenant_id: string;
  tenant_name: string;
  application_count: number;
  account_count: number;
  resource_count: number;
  average_confidence: number;
  protected_count: number;
}

export interface MSPOverview {
  total_tenants: number;
  total_applications: number;
  total_resources: number;
  average_confidence: number;
  tenants: TenantStats[];
}

export interface APIKey {
  id: string;
  name: string;
  key_prefix: string;
  scopes: string[];
  status: "active" | "revoked";
  expires_at: string | null;
  last_used_at: string | null;
  created_at: string;
}

export interface APIKeyCreate {
  name: string;
  scopes: string[];
  expires_at?: string;
}

export interface APIKeyCreated extends APIKey {
  raw_key: string; // Only returned on creation
}

export interface FailurePrediction {
  id: string;
  application_id: string | null;
  prediction_type: "rpo_breach" | "capacity_exhaustion" | "snapshot_failure" | "replication_lag";
  probability: number;
  predicted_at: string;
  confidence: number;
  factors: string[];
  recommendation: string;
  resolved: boolean;
  created_at: string;
}

export interface ReportTemplate {
  id: string;
  tenant_id: string | null;
  name: string;
  logo_url: string | null;
  primary_color: string;
  secondary_color: string;
  company_name: string | null;
  header_text: string | null;
  footer_text: string | null;
  sections: string[];
  is_default: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReportTemplateCreate {
  name: string;
  company_name?: string | null;
  logo_url?: string | null;
  primary_color?: string;
  secondary_color?: string;
  header_text?: string | null;
  footer_text?: string | null;
  sections_json?: string;
  is_default?: boolean;
}

export interface ServiceNowConfig {
  id?: string;
  instance_url: string;
  username: string;
  password: string;
  category: string;
}

export interface AnomalyRecord {
  id: string;
  resource_id: string | null;
  application_id: string | null;
  anomaly_type: string;
  severity: "critical" | "warning" | "info";
  metric_value: number;
  baseline_value: number;
  z_score: number;
  details: Record<string, unknown>;
  resolved: boolean;
  created_at: string;
}

export interface AnomalyListResponse {
  items: AnomalyRecord[];
  total: number;
}

export interface AIRunbookGenerationResponse {
  application_id: string;
  name: string;
  source: string;
  steps: AIRunbookStep[];
  error?: string;
}

export interface AIRunbookStep {
  order: number;
  action: string;
  name: string;
  description: string;
  params: Record<string, unknown>;
}

export interface AIRunbookOptimization {
  runbook_id: string;
  runbook_name: string;
  source: string;
  suggestions: AIOptimizationSuggestion[];
}

export interface AIOptimizationSuggestion {
  category: string;
  title: string;
  description: string;
  priority: "high" | "medium" | "low";
  affected_steps: number[];
}

export interface AIRecoveryExplanation {
  application_id: string;
  application_name: string;
  source: string;
  explanation: string;
  error?: string;
}

export interface AICostRecommendation {
  id: string;
  title: string;
  description: string;
  estimated_savings_monthly: number;
  category: string;
  priority: "high" | "medium" | "low";
  action_label: string;
}

export interface AICostPrediction {
  current_monthly: number;
  growth_rate_monthly: number;
  recent_storage_gb: number;
  prior_storage_gb: number;
  projections: { month: string; projected_monthly: number }[];
  currency: string;
}

export interface UsagePatterns {
  patterns_detected: boolean;
  total_snapshots_analyzed: number;
  analysis_period_days: number;
  hour_distribution: Record<string, number>;
  weekday_distribution: Record<string, number>;
  suggestions: UsagePatternSuggestion[];
  message?: string;
}

export interface UsagePatternSuggestion {
  type: string;
  title: string;
  description: string;
}
