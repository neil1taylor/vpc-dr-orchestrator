import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { reportsApi } from "../api/reports";

export function useDashboard() {
  return useQuery({
    queryKey: ["dashboard"],
    queryFn: reportsApi.getDashboard,
  });
}

export function useComplianceReport() {
  return useQuery({
    queryKey: ["compliance"],
    queryFn: reportsApi.getCompliance,
  });
}

export function useComplianceEntries() {
  return useQuery({
    queryKey: ["compliance-entries"],
    queryFn: reportsApi.getComplianceEntries,
  });
}

export function useCostSummary() {
  return useQuery({
    queryKey: ["cost-summary"],
    queryFn: reportsApi.getCostSummary,
  });
}

export function useApplicationCost(appId: string | null) {
  return useQuery({
    queryKey: ["cost", appId],
    queryFn: () => reportsApi.getApplicationCost(appId!),
    enabled: !!appId,
  });
}

export function useTierCostComparison(appId: string | null) {
  return useQuery({
    queryKey: ["cost-compare", appId],
    queryFn: () => reportsApi.compareTierCosts(appId!),
    enabled: !!appId,
  });
}

export function useSnapshotMetrics() {
  return useQuery({
    queryKey: ["snapshot-metrics"],
    queryFn: reportsApi.getSnapshotMetrics,
  });
}

export function useStorageMetrics() {
  return useQuery({
    queryKey: ["storage-metrics"],
    queryFn: reportsApi.getStorageMetrics,
  });
}

export function useSystemEvents(limit = 20) {
  return useQuery({
    queryKey: ["system-events", limit],
    queryFn: () => reportsApi.getEvents(limit),
    refetchInterval: 30_000,
  });
}

export function useCostRecommendations() {
  return useQuery({
    queryKey: ["cost-recommendations"],
    queryFn: reportsApi.getCostRecommendations,
  });
}

export function useCostTrend() {
  return useQuery({
    queryKey: ["cost-trend"],
    queryFn: reportsApi.getCostTrend,
  });
}

export function useExecutiveReport() {
  return useQuery({
    queryKey: ["executive-report"],
    queryFn: reportsApi.getExecutiveReport,
  });
}

export function useGenerateReport() {
  return useMutation({
    mutationFn: (format: "pdf" | "docx") => reportsApi.generateReport(format),
  });
}

// --- Phase 3: Anomaly Detection ---

export function useAnomalies(applicationId?: string, resolved = false) {
  return useQuery({
    queryKey: ["anomalies", applicationId, resolved],
    queryFn: () => reportsApi.getAnomalies(applicationId, resolved),
    refetchInterval: 60_000,
  });
}

export function useResolveAnomaly() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (anomalyId: string) => reportsApi.resolveAnomaly(anomalyId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["anomalies"] }),
  });
}

// --- Phase 3: AI Features ---

export function useAIGenerateRunbook() {
  return useMutation({
    mutationFn: (applicationId: string) => reportsApi.aiGenerateRunbook(applicationId),
  });
}

export function useAIOptimizeRunbook() {
  return useMutation({
    mutationFn: (runbookId: string) => reportsApi.aiOptimizeRunbook(runbookId),
  });
}

export function useAIExplainPlan(applicationId: string | null) {
  return useQuery({
    queryKey: ["ai-explain-plan", applicationId],
    queryFn: () => reportsApi.aiExplainPlan(applicationId!),
    enabled: !!applicationId,
  });
}

export function useAICostRecommendations() {
  return useQuery({
    queryKey: ["ai-cost-recommendations"],
    queryFn: reportsApi.aiCostRecommendations,
  });
}

export function useAIUsagePatterns() {
  return useQuery({
    queryKey: ["ai-usage-patterns"],
    queryFn: reportsApi.aiUsagePatterns,
  });
}

export function useAICostPrediction(months = 6) {
  return useQuery({
    queryKey: ["ai-cost-prediction", months],
    queryFn: () => reportsApi.aiCostPrediction(months),
  });
}
