import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useDashboard", () => ({
  useAnomalies: vi.fn(),
  useResolveAnomaly: vi.fn(),
}));

import { useAnomalies, useResolveAnomaly } from "../../hooks/useDashboard";
const mockUseAnomalies = useAnomalies as ReturnType<typeof vi.fn>;
const mockUseResolveAnomaly = useResolveAnomaly as ReturnType<typeof vi.fn>;

function renderWithProviders(ui: ReactNode) {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

import { AnomalyAlert } from "./AnomalyAlert";

describe("AnomalyAlert", () => {
  beforeEach(() => {
    mockUseResolveAnomaly.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
  });

  it("shows loading state", () => {
    mockUseAnomalies.mockReturnValue({ data: null, isLoading: true });

    renderWithProviders(<AnomalyAlert />);

    expect(screen.getByText("Loading anomalies...")).toBeInTheDocument();
  });

  it("renders nothing when there are no anomalies", () => {
    mockUseAnomalies.mockReturnValue({
      data: { items: [], total: 0 },
      isLoading: false,
    });

    const { container } = renderWithProviders(<AnomalyAlert />);
    expect(container.innerHTML).toBe("");
  });

  it("renders anomalies with severity labels", () => {
    mockUseAnomalies.mockReturnValue({
      data: {
        items: [
          {
            id: "anom-1",
            resource_id: null,
            application_id: "app-1",
            anomaly_type: "snapshot_size_spike",
            severity: "critical",
            metric_value: 150,
            baseline_value: 50,
            z_score: 3.5,
            details: { message: "Snapshot size tripled" },
            resolved: false,
            created_at: "2026-01-15T10:00:00Z",
          },
          {
            id: "anom-2",
            resource_id: null,
            application_id: "app-1",
            anomaly_type: "change_rate_spike",
            severity: "warning",
            metric_value: 0,
            baseline_value: 1,
            z_score: 2.0,
            details: { message: "Change rate increased" },
            resolved: false,
            created_at: "2026-01-15T11:00:00Z",
          },
        ],
        total: 2,
      },
      isLoading: false,
    });

    renderWithProviders(<AnomalyAlert />);

    expect(screen.getByText("Anomaly Alerts")).toBeInTheDocument();
    expect(screen.getByText("2 active")).toBeInTheDocument();
    expect(screen.getByText("Snapshot Size Spike")).toBeInTheDocument();
    expect(screen.getByText("Critical")).toBeInTheDocument();
    expect(screen.getByText("Change Rate Spike")).toBeInTheDocument();
    expect(screen.getByText("Warning")).toBeInTheDocument();
  });

  it("shows z-score when greater than 0", () => {
    mockUseAnomalies.mockReturnValue({
      data: {
        items: [
          {
            id: "anom-1",
            resource_id: null,
            application_id: "app-1",
            anomaly_type: "change_rate_spike",
            severity: "critical",
            metric_value: 100,
            baseline_value: 20,
            z_score: 4.2,
            details: {},
            resolved: false,
            created_at: "2026-01-15T10:00:00Z",
          },
        ],
        total: 1,
      },
      isLoading: false,
    });

    renderWithProviders(<AnomalyAlert />);

    expect(screen.getByText("z-score: 4.2")).toBeInTheDocument();
  });

  it("renders with applicationId filter", () => {
    mockUseAnomalies.mockReturnValue({
      data: { items: [], total: 0 },
      isLoading: false,
    });

    const { container } = renderWithProviders(
      <AnomalyAlert applicationId="app-1" />,
    );
    expect(container.innerHTML).toBe("");
    expect(mockUseAnomalies).toHaveBeenCalledWith("app-1", false);
  });
});
