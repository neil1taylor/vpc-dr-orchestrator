import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { reportsApi } from "./reports";

vi.mock("./client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    put: vi.fn(),
  },
}));

const mockClient = apiClient as unknown as Record<string, ReturnType<typeof vi.fn>>;

describe("reportsApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("getDashboard", () => {
    it("sends GET /reports/dashboard", async () => {
      const mockDashboard = {
        total_applications: 10,
        protected_applications: 8,
        overall_confidence: 0.92,
      };
      mockClient.get.mockResolvedValue({ data: mockDashboard });

      const result = await reportsApi.getDashboard();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/dashboard");
      expect(result).toEqual(mockDashboard);
    });
  });

  describe("getCompliance", () => {
    it("sends GET /reports/compliance", async () => {
      const mockCompliance = [{ id: "rpt-1", status: "compliant" }];
      mockClient.get.mockResolvedValue({ data: mockCompliance });

      const result = await reportsApi.getCompliance();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/compliance");
      expect(result).toEqual(mockCompliance);
    });
  });

  describe("getComplianceEntries", () => {
    it("sends GET /reports/compliance/entries", async () => {
      const mockEntries = [{ id: "entry-1", rule: "RPO met" }];
      mockClient.get.mockResolvedValue({ data: mockEntries });

      const result = await reportsApi.getComplianceEntries();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/compliance/entries");
      expect(result).toEqual(mockEntries);
    });
  });

  describe("getCostSummary", () => {
    it("sends GET /reports/cost-summary", async () => {
      const mockCostSummary = { total_monthly: 1500, breakdown: [] };
      mockClient.get.mockResolvedValue({ data: mockCostSummary });

      const result = await reportsApi.getCostSummary();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/cost-summary");
      expect(result).toEqual(mockCostSummary);
    });
  });

  describe("getApplicationCost", () => {
    it("sends GET /applications/{appId}/cost", async () => {
      const mockCost = { monthly_cost: 250, storage_cost: 100 };
      mockClient.get.mockResolvedValue({ data: mockCost });

      const result = await reportsApi.getApplicationCost("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-1/cost");
      expect(result).toEqual(mockCost);
    });
  });

  describe("compareTierCosts", () => {
    it("sends GET /applications/{appId}/cost/compare", async () => {
      const mockComparison = [
        { tier: "essential", monthly_cost: 100 },
        { tier: "business", monthly_cost: 300 },
      ];
      mockClient.get.mockResolvedValue({ data: mockComparison });

      const result = await reportsApi.compareTierCosts("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-1/cost/compare");
      expect(result).toEqual(mockComparison);
    });
  });

  describe("getSnapshotMetrics", () => {
    it("sends GET /reports/metrics/snapshots", async () => {
      const mockMetrics = { total_snapshots: 150, success_rate: 0.99 };
      mockClient.get.mockResolvedValue({ data: mockMetrics });

      const result = await reportsApi.getSnapshotMetrics();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/metrics/snapshots");
      expect(result).toEqual(mockMetrics);
    });
  });

  describe("getStorageMetrics", () => {
    it("sends GET /reports/metrics/storage", async () => {
      const mockStorage = { total_gb: 500, used_gb: 350 };
      mockClient.get.mockResolvedValue({ data: mockStorage });

      const result = await reportsApi.getStorageMetrics();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/metrics/storage");
      expect(result).toEqual(mockStorage);
    });
  });

  describe("getEvents", () => {
    it("sends GET /reports/events with default limit", async () => {
      const mockEvents = [{ id: "evt-1", type: "snapshot_created" }];
      mockClient.get.mockResolvedValue({ data: mockEvents });

      const result = await reportsApi.getEvents();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/events", {
        params: { limit: 20 },
      });
      expect(result).toEqual(mockEvents);
    });

    it("sends GET /reports/events with custom limit", async () => {
      const mockEvents = [{ id: "evt-1" }];
      mockClient.get.mockResolvedValue({ data: mockEvents });

      const result = await reportsApi.getEvents(50);

      expect(mockClient.get).toHaveBeenCalledWith("/reports/events", {
        params: { limit: 50 },
      });
      expect(result).toEqual(mockEvents);
    });
  });

  describe("getCostRecommendations", () => {
    it("sends GET /reports/cost/recommendations", async () => {
      const mockRecs = [{ id: "rec-1", suggestion: "Downgrade tier" }];
      mockClient.get.mockResolvedValue({ data: mockRecs });

      const result = await reportsApi.getCostRecommendations();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/cost/recommendations");
      expect(result).toEqual(mockRecs);
    });
  });

  describe("getCostTrend", () => {
    it("sends GET /reports/cost/trend", async () => {
      const mockTrend = [{ month: "2026-01", cost: 1200 }];
      mockClient.get.mockResolvedValue({ data: mockTrend });

      const result = await reportsApi.getCostTrend();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/cost/trend");
      expect(result).toEqual(mockTrend);
    });
  });

  describe("getExecutiveReport", () => {
    it("sends GET /reports/executive", async () => {
      const mockReport = { summary: "All systems protected" };
      mockClient.get.mockResolvedValue({ data: mockReport });

      const result = await reportsApi.getExecutiveReport();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/executive");
      expect(result).toEqual(mockReport);
    });
  });

  describe("generateReport", () => {
    it("sends POST /reports/generate with pdf format", async () => {
      const mockResponse = { download_url: "https://cos.example.com/report.pdf" };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.generateReport("pdf");

      expect(mockClient.post).toHaveBeenCalledWith("/reports/generate", { format: "pdf" });
      expect(result).toEqual(mockResponse);
    });

    it("sends POST /reports/generate with docx format", async () => {
      const mockResponse = { download_url: "https://cos.example.com/report.docx" };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.generateReport("docx");

      expect(mockClient.post).toHaveBeenCalledWith("/reports/generate", { format: "docx" });
      expect(result).toEqual(mockResponse);
    });
  });

  describe("getAnomalies", () => {
    it("sends GET /reports/anomalies with defaults (no applicationId, resolved=false)", async () => {
      const mockAnomalies = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockAnomalies });

      const result = await reportsApi.getAnomalies();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/anomalies", {
        params: { resolved: false },
      });
      expect(result).toEqual(mockAnomalies);
    });

    it("sends GET /reports/anomalies with applicationId filter", async () => {
      const mockAnomalies = { items: [{ id: "anom-1" }], total: 1 };
      mockClient.get.mockResolvedValue({ data: mockAnomalies });

      const result = await reportsApi.getAnomalies("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/reports/anomalies", {
        params: { application_id: "app-1", resolved: false },
      });
      expect(result).toEqual(mockAnomalies);
    });

    it("sends GET /reports/anomalies with resolved=true", async () => {
      const mockAnomalies = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockAnomalies });

      const result = await reportsApi.getAnomalies(undefined, true);

      expect(mockClient.get).toHaveBeenCalledWith("/reports/anomalies", {
        params: { resolved: true },
      });
      expect(result).toEqual(mockAnomalies);
    });

    it("sends GET /reports/anomalies with applicationId and resolved=true", async () => {
      const mockAnomalies = { items: [{ id: "anom-2" }], total: 1 };
      mockClient.get.mockResolvedValue({ data: mockAnomalies });

      const result = await reportsApi.getAnomalies("app-2", true);

      expect(mockClient.get).toHaveBeenCalledWith("/reports/anomalies", {
        params: { application_id: "app-2", resolved: true },
      });
      expect(result).toEqual(mockAnomalies);
    });
  });

  describe("resolveAnomaly", () => {
    it("sends POST /reports/anomalies/{anomalyId}/resolve", async () => {
      const mockResponse = { id: "anom-1", resolved: true };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.resolveAnomaly("anom-1");

      expect(mockClient.post).toHaveBeenCalledWith("/reports/anomalies/anom-1/resolve");
      expect(result).toEqual(mockResponse);
    });
  });

  describe("runAnomalyDetection", () => {
    it("sends POST /reports/anomalies/detect", async () => {
      const mockResponse = { detected: 3 };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.runAnomalyDetection();

      expect(mockClient.post).toHaveBeenCalledWith("/reports/anomalies/detect");
      expect(result).toEqual(mockResponse);
    });
  });

  describe("aiGenerateRunbook", () => {
    it("sends POST /reports/ai/generate-runbook/{applicationId}", async () => {
      const mockResponse = { runbook_id: "rb-1", steps: [] };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.aiGenerateRunbook("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/reports/ai/generate-runbook/app-1");
      expect(result).toEqual(mockResponse);
    });
  });

  describe("aiOptimizeRunbook", () => {
    it("sends POST /reports/ai/optimize-runbook/{runbookId}", async () => {
      const mockResponse = { optimizations: ["Reduce step count"] };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await reportsApi.aiOptimizeRunbook("rb-1");

      expect(mockClient.post).toHaveBeenCalledWith("/reports/ai/optimize-runbook/rb-1");
      expect(result).toEqual(mockResponse);
    });
  });

  describe("aiExplainPlan", () => {
    it("sends GET /reports/ai/explain-plan/{applicationId}", async () => {
      const mockExplanation = { explanation: "This recovery plan..." };
      mockClient.get.mockResolvedValue({ data: mockExplanation });

      const result = await reportsApi.aiExplainPlan("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/reports/ai/explain-plan/app-1");
      expect(result).toEqual(mockExplanation);
    });
  });

  describe("aiCostRecommendations", () => {
    it("sends GET /reports/ai/cost-recommendations", async () => {
      const mockRecs = { recommendations: [{ id: "rec-1" }] };
      mockClient.get.mockResolvedValue({ data: mockRecs });

      const result = await reportsApi.aiCostRecommendations();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/ai/cost-recommendations");
      expect(result).toEqual(mockRecs);
    });
  });

  describe("aiUsagePatterns", () => {
    it("sends GET /reports/ai/usage-patterns", async () => {
      const mockPatterns = { patterns: [] };
      mockClient.get.mockResolvedValue({ data: mockPatterns });

      const result = await reportsApi.aiUsagePatterns();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/ai/usage-patterns");
      expect(result).toEqual(mockPatterns);
    });
  });

  describe("aiCostPrediction", () => {
    it("sends GET /reports/ai/cost-prediction with default months=6", async () => {
      const mockPrediction = { predictions: [] };
      mockClient.get.mockResolvedValue({ data: mockPrediction });

      const result = await reportsApi.aiCostPrediction();

      expect(mockClient.get).toHaveBeenCalledWith("/reports/ai/cost-prediction", {
        params: { months: 6 },
      });
      expect(result).toEqual(mockPrediction);
    });

    it("sends GET /reports/ai/cost-prediction with custom months", async () => {
      const mockPrediction = { predictions: [] };
      mockClient.get.mockResolvedValue({ data: mockPrediction });

      const result = await reportsApi.aiCostPrediction(12);

      expect(mockClient.get).toHaveBeenCalledWith("/reports/ai/cost-prediction", {
        params: { months: 12 },
      });
      expect(result).toEqual(mockPrediction);
    });
  });
});
