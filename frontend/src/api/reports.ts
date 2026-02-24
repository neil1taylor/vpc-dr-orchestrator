import apiClient from "./client";
import type {
  DashboardSummary,
  ComplianceReport,
  ComplianceEntry,
  CostEstimate,
  CostSummaryResponse,
  TierCostComparison,
  SnapshotMetrics,
  StorageMetrics,
  SystemEvent,
  CostRecommendation,
  CostTrend,
  ExecutiveReportData,
  AnomalyListResponse,
  AIRunbookGenerationResponse,
  AIRunbookOptimization,
  AIRecoveryExplanation,
  AICostRecommendation,
  AICostPrediction,
  UsagePatterns,
} from "../types";

export const reportsApi = {
  getDashboard: () =>
    apiClient.get<DashboardSummary>("/reports/dashboard").then((r) => r.data),

  getCompliance: () =>
    apiClient.get<ComplianceReport[]>("/reports/compliance").then((r) => r.data),

  getComplianceEntries: () =>
    apiClient.get<ComplianceEntry[]>("/reports/compliance/entries").then((r) => r.data),

  getCostSummary: () =>
    apiClient.get<CostSummaryResponse>("/reports/cost-summary").then((r) => r.data),

  getApplicationCost: (appId: string) =>
    apiClient.get<CostEstimate>(`/applications/${appId}/cost`).then((r) => r.data),

  compareTierCosts: (appId: string) =>
    apiClient.get<TierCostComparison[]>(`/applications/${appId}/cost/compare`).then((r) => r.data),

  getSnapshotMetrics: () =>
    apiClient.get<SnapshotMetrics>("/reports/metrics/snapshots").then((r) => r.data),

  getStorageMetrics: () =>
    apiClient.get<StorageMetrics>("/reports/metrics/storage").then((r) => r.data),

  getEvents: (limit = 20) =>
    apiClient.get<SystemEvent[]>("/reports/events", { params: { limit } }).then((r) => r.data),

  getCostRecommendations: () =>
    apiClient.get<CostRecommendation[]>("/reports/cost/recommendations").then((r) => r.data),

  getCostTrend: () =>
    apiClient.get<CostTrend[]>("/reports/cost/trend").then((r) => r.data),

  getExecutiveReport: () =>
    apiClient.get<ExecutiveReportData>("/reports/executive").then((r) => r.data),

  generateReport: (format: "pdf" | "docx") =>
    apiClient.post<{ download_url: string }>("/reports/generate", { format }).then((r) => r.data),

  // --- Phase 3: Anomaly Detection ---

  getAnomalies: (applicationId?: string, resolved = false) =>
    apiClient
      .get<AnomalyListResponse>("/reports/anomalies", {
        params: {
          ...(applicationId ? { application_id: applicationId } : {}),
          resolved,
        },
      })
      .then((r) => r.data),

  resolveAnomaly: (anomalyId: string) =>
    apiClient.post(`/reports/anomalies/${anomalyId}/resolve`).then((r) => r.data),

  runAnomalyDetection: () =>
    apiClient.post("/reports/anomalies/detect").then((r) => r.data),

  // --- Phase 3: AI Features ---

  aiGenerateRunbook: (applicationId: string) =>
    apiClient
      .post<AIRunbookGenerationResponse>(`/reports/ai/generate-runbook/${applicationId}`)
      .then((r) => r.data),

  aiOptimizeRunbook: (runbookId: string) =>
    apiClient
      .post<AIRunbookOptimization>(`/reports/ai/optimize-runbook/${runbookId}`)
      .then((r) => r.data),

  aiExplainPlan: (applicationId: string) =>
    apiClient
      .get<AIRecoveryExplanation>(`/reports/ai/explain-plan/${applicationId}`)
      .then((r) => r.data),

  aiCostRecommendations: () =>
    apiClient
      .get<{ recommendations: AICostRecommendation[] }>("/reports/ai/cost-recommendations")
      .then((r) => r.data),

  aiUsagePatterns: () =>
    apiClient.get<UsagePatterns>("/reports/ai/usage-patterns").then((r) => r.data),

  aiCostPrediction: (months = 6) =>
    apiClient
      .get<AICostPrediction>("/reports/ai/cost-prediction", { params: { months } })
      .then((r) => r.data),
};
