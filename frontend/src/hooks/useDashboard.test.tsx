import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/reports", () => ({
  reportsApi: {
    getDashboard: vi.fn(),
    getCompliance: vi.fn(),
    getComplianceEntries: vi.fn(),
    getCostSummary: vi.fn(),
    getApplicationCost: vi.fn(),
    compareTierCosts: vi.fn(),
    getSnapshotMetrics: vi.fn(),
    getStorageMetrics: vi.fn(),
    getEvents: vi.fn(),
    getCostRecommendations: vi.fn(),
    getCostTrend: vi.fn(),
    getExecutiveReport: vi.fn(),
    generateReport: vi.fn(),
    getAnomalies: vi.fn(),
    resolveAnomaly: vi.fn(),
    aiGenerateRunbook: vi.fn(),
    aiOptimizeRunbook: vi.fn(),
    aiExplainPlan: vi.fn(),
    aiCostRecommendations: vi.fn(),
    aiUsagePatterns: vi.fn(),
    aiCostPrediction: vi.fn(),
  },
}));

import { reportsApi } from "../api/reports";
import {
  useDashboard,
  useComplianceReport,
  useComplianceEntries,
  useCostSummary,
  useApplicationCost,
  useTierCostComparison,
  useSnapshotMetrics,
  useStorageMetrics,
  useSystemEvents,
  useCostRecommendations,
  useCostTrend,
  useExecutiveReport,
  useGenerateReport,
  useAnomalies,
  useResolveAnomaly,
  useAIGenerateRunbook,
  useAIOptimizeRunbook,
  useAIExplainPlan,
  useAICostRecommendations,
  useAIUsagePatterns,
  useAICostPrediction,
} from "./useDashboard";

const mockApi = reportsApi as unknown as Record<
  string,
  ReturnType<typeof vi.fn>
>;

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("useDashboard", () => {
  it("fetches dashboard summary", async () => {
    const mockData = {
      total_applications: 5,
      protected_applications: 3,
      overall_confidence: 85,
    };
    mockApi.getDashboard.mockResolvedValue(mockData);

    const { result } = renderHook(() => useDashboard(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.getDashboard).toHaveBeenCalled();
  });

  it("handles dashboard fetch error", async () => {
    mockApi.getDashboard.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useDashboard(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useComplianceReport", () => {
  it("fetches compliance reports", async () => {
    const mockData = [
      { application_id: "app-1", compliant: true, score: 95 },
    ];
    mockApi.getCompliance.mockResolvedValue(mockData);

    const { result } = renderHook(() => useComplianceReport(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useComplianceEntries", () => {
  it("fetches compliance entries", async () => {
    const mockData = [{ id: "entry-1", rule: "RPO Check", status: "pass" }];
    mockApi.getComplianceEntries.mockResolvedValue(mockData);

    const { result } = renderHook(() => useComplianceEntries(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useCostSummary", () => {
  it("fetches cost summary data", async () => {
    const mockData = {
      total_monthly: 1200,
      by_tier: { essential: 200, business: 500, critical: 500 },
    };
    mockApi.getCostSummary.mockResolvedValue(mockData);

    const { result } = renderHook(() => useCostSummary(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useApplicationCost", () => {
  it("fetches cost for a specific application", async () => {
    const mockData = { monthly_cost: 150, breakdown: [] };
    mockApi.getApplicationCost.mockResolvedValue(mockData);

    const { result } = renderHook(() => useApplicationCost("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.getApplicationCost).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when appId is null", async () => {
    const { result } = renderHook(() => useApplicationCost(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.getApplicationCost).not.toHaveBeenCalled();
  });
});

describe("useTierCostComparison", () => {
  it("fetches tier cost comparison for an app", async () => {
    const mockData = [
      { tier: "essential", monthly: 50 },
      { tier: "business", monthly: 150 },
    ];
    mockApi.compareTierCosts.mockResolvedValue(mockData);

    const { result } = renderHook(() => useTierCostComparison("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.compareTierCosts).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when appId is null", async () => {
    const { result } = renderHook(() => useTierCostComparison(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.compareTierCosts).not.toHaveBeenCalled();
  });
});

describe("useSnapshotMetrics", () => {
  it("fetches snapshot metrics", async () => {
    const mockData = { total_snapshots: 42, success_rate: 98.5 };
    mockApi.getSnapshotMetrics.mockResolvedValue(mockData);

    const { result } = renderHook(() => useSnapshotMetrics(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useStorageMetrics", () => {
  it("fetches storage metrics", async () => {
    const mockData = { total_gb: 500, used_gb: 320 };
    mockApi.getStorageMetrics.mockResolvedValue(mockData);

    const { result } = renderHook(() => useStorageMetrics(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useSystemEvents", () => {
  it("fetches system events with default limit", async () => {
    const mockData = [{ id: "evt-1", type: "snapshot_created" }];
    mockApi.getEvents.mockResolvedValue(mockData);

    const { result } = renderHook(() => useSystemEvents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.getEvents).toHaveBeenCalledWith(20);
  });

  it("fetches system events with custom limit", async () => {
    mockApi.getEvents.mockResolvedValue([]);

    const { result } = renderHook(() => useSystemEvents(50), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.getEvents).toHaveBeenCalledWith(50);
  });
});

describe("useCostRecommendations", () => {
  it("fetches cost recommendations", async () => {
    const mockData = [{ id: "rec-1", suggestion: "Downgrade tier" }];
    mockApi.getCostRecommendations.mockResolvedValue(mockData);

    const { result } = renderHook(() => useCostRecommendations(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useCostTrend", () => {
  it("fetches cost trend data", async () => {
    const mockData = [{ month: "2025-01", total: 1000 }];
    mockApi.getCostTrend.mockResolvedValue(mockData);

    const { result } = renderHook(() => useCostTrend(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useExecutiveReport", () => {
  it("fetches executive report data", async () => {
    const mockData = { summary: "All systems protected", confidence: 92 };
    mockApi.getExecutiveReport.mockResolvedValue(mockData);

    const { result } = renderHook(() => useExecutiveReport(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useGenerateReport", () => {
  it("generates a report in PDF format", async () => {
    const mockResult = { download_url: "https://example.com/report.pdf" };
    mockApi.generateReport.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useGenerateReport(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("pdf");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.generateReport).toHaveBeenCalledWith("pdf");
  });

  it("generates a report in DOCX format", async () => {
    const mockResult = { download_url: "https://example.com/report.docx" };
    mockApi.generateReport.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useGenerateReport(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("docx");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.generateReport).toHaveBeenCalledWith("docx");
  });
});

describe("useAnomalies", () => {
  it("fetches anomalies with default params", async () => {
    const mockData = { anomalies: [], total: 0 };
    mockApi.getAnomalies.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAnomalies(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.getAnomalies).toHaveBeenCalledWith(undefined, false);
  });

  it("fetches anomalies filtered by applicationId", async () => {
    const mockData = { anomalies: [{ id: "anom-1" }], total: 1 };
    mockApi.getAnomalies.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAnomalies("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.getAnomalies).toHaveBeenCalledWith("app-1", false);
  });

  it("fetches resolved anomalies", async () => {
    mockApi.getAnomalies.mockResolvedValue({ anomalies: [], total: 0 });

    const { result } = renderHook(() => useAnomalies(undefined, true), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.getAnomalies).toHaveBeenCalledWith(undefined, true);
  });
});

describe("useResolveAnomaly", () => {
  it("resolves an anomaly", async () => {
    mockApi.resolveAnomaly.mockResolvedValue({ id: "anom-1", resolved: true });

    const { result } = renderHook(() => useResolveAnomaly(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("anom-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.resolveAnomaly).toHaveBeenCalledWith("anom-1");
  });
});

describe("useAIGenerateRunbook", () => {
  it("generates an AI runbook for an application", async () => {
    const mockResult = { runbook_id: "rb-1", steps: [] };
    mockApi.aiGenerateRunbook.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useAIGenerateRunbook(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.aiGenerateRunbook).toHaveBeenCalledWith("app-1");
  });
});

describe("useAIOptimizeRunbook", () => {
  it("optimizes a runbook via AI", async () => {
    const mockResult = { suggestions: ["Reorder step 2 and 3"] };
    mockApi.aiOptimizeRunbook.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useAIOptimizeRunbook(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("rb-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.aiOptimizeRunbook).toHaveBeenCalledWith("rb-1");
  });
});

describe("useAIExplainPlan", () => {
  it("fetches AI explanation for an application plan", async () => {
    const mockData = { explanation: "This plan covers..." };
    mockApi.aiExplainPlan.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAIExplainPlan("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.aiExplainPlan).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when applicationId is null", async () => {
    const { result } = renderHook(() => useAIExplainPlan(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.aiExplainPlan).not.toHaveBeenCalled();
  });
});

describe("useAICostRecommendations", () => {
  it("fetches AI cost recommendations", async () => {
    const mockData = { recommendations: [{ id: "rec-1" }] };
    mockApi.aiCostRecommendations.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAICostRecommendations(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useAIUsagePatterns", () => {
  it("fetches AI usage patterns", async () => {
    const mockData = { patterns: [], summary: "Normal usage" };
    mockApi.aiUsagePatterns.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAIUsagePatterns(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
  });
});

describe("useAICostPrediction", () => {
  it("fetches AI cost prediction with default months", async () => {
    const mockData = { predictions: [], confidence: 0.9 };
    mockApi.aiCostPrediction.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAICostPrediction(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.aiCostPrediction).toHaveBeenCalledWith(6);
  });

  it("fetches AI cost prediction with custom months", async () => {
    mockApi.aiCostPrediction.mockResolvedValue({ predictions: [] });

    const { result } = renderHook(() => useAICostPrediction(12), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.aiCostPrediction).toHaveBeenCalledWith(12);
  });
});
