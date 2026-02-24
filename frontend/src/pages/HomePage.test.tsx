import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useDashboard", () => ({
  useDashboard: vi.fn(),
  useCostSummary: vi.fn(),
}));

vi.mock("../hooks/useSettings", () => ({
  useAccounts: vi.fn(),
}));

vi.mock("../hooks/useApplications", () => ({
  useApplications: vi.fn(),
}));

vi.mock("../hooks/useReplication", () => ({
  useReplicationStatus: vi.fn(),
  useTakeSnapshot: vi.fn(),
}));

vi.mock("../components/dashboard/ConfidenceDashboard", () => ({
  ConfidenceDashboard: () => <div data-testid="confidence-dashboard" />,
}));

vi.mock("../components/dashboard/ReplicationHealth", () => ({
  ReplicationHealth: () => <div data-testid="replication-health" />,
}));

vi.mock("../components/dashboard/CostSummary", () => ({
  CostSummary: () => <div data-testid="cost-summary" />,
}));

vi.mock("../components/dashboard/AgentHealth", () => ({
  AgentHealth: () => <div data-testid="agent-health" />,
}));

vi.mock("../components/dashboard/SnapshotMetrics", () => ({
  SnapshotMetrics: () => <div data-testid="snapshot-metrics" />,
}));

vi.mock("../components/dashboard/StorageConsumption", () => ({
  StorageConsumption: () => <div data-testid="storage-consumption" />,
}));

vi.mock("../components/dashboard/EventTimeline", () => ({
  EventTimeline: () => <div data-testid="event-timeline" />,
}));

import { useDashboard } from "../hooks/useDashboard";
import { useAccounts } from "../hooks/useSettings";

const mockUseDashboard = useDashboard as ReturnType<typeof vi.fn>;
const mockUseAccounts = useAccounts as ReturnType<typeof vi.fn>;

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

import HomePage from "./HomePage";

describe("HomePage", () => {
  it("shows loading state", () => {
    mockUseDashboard.mockReturnValue({ data: null, isLoading: true });
    mockUseAccounts.mockReturnValue({ data: null, isLoading: true });

    renderWithProviders(<HomePage />);

    expect(screen.getByText("Dashboard")).toBeInTheDocument();
    expect(screen.getByText("Loading dashboard...")).toBeInTheDocument();
  });

  it("shows welcome message when no accounts connected", () => {
    mockUseDashboard.mockReturnValue({ data: null, isLoading: false });
    mockUseAccounts.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<HomePage />);

    expect(screen.getByText("Dashboard")).toBeInTheDocument();
    expect(
      screen.getByText("Welcome to DR Orchestrator"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("Connect your IBM Cloud account to get started."),
    ).toBeInTheDocument();
  });

  it("shows no applications message when accounts exist but no apps", () => {
    mockUseDashboard.mockReturnValue({
      data: {
        total_applications: 0,
        protected_applications: 0,
        at_risk_applications: 0,
        average_confidence: 0,
        active_alerts: 0,
        upcoming_tests: 0,
        estimated_monthly_cost: 0,
      },
      isLoading: false,
    });
    mockUseAccounts.mockReturnValue({
      data: [{ id: "acct-1", name: "Prod", ibm_cloud_account_id: "abc", status: "active" }],
      isLoading: false,
    });

    renderWithProviders(<HomePage />);

    expect(
      screen.getByText("No applications configured"),
    ).toBeInTheDocument();
  });

  it("renders full dashboard with summary tiles when data is available", () => {
    mockUseDashboard.mockReturnValue({
      data: {
        total_applications: 5,
        protected_applications: 4,
        at_risk_applications: 1,
        average_confidence: 82,
        active_alerts: 2,
        upcoming_tests: 1,
        estimated_monthly_cost: 350,
      },
      isLoading: false,
    });
    mockUseAccounts.mockReturnValue({
      data: [{ id: "acct-1", name: "Prod", ibm_cloud_account_id: "abc", status: "active" }],
      isLoading: false,
    });

    renderWithProviders(<HomePage />);

    expect(screen.getByText("Dashboard")).toBeInTheDocument();
    expect(screen.getByText("Total Applications")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText("Protected")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("Avg Confidence")).toBeInTheDocument();
    expect(screen.getByText("82%")).toBeInTheDocument();
    expect(screen.getByText("Active Alerts")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
  });

  it("renders operational view toggle", () => {
    mockUseDashboard.mockReturnValue({
      data: {
        total_applications: 1,
        protected_applications: 1,
        at_risk_applications: 0,
        average_confidence: 90,
        active_alerts: 0,
        upcoming_tests: 0,
        estimated_monthly_cost: 0,
      },
      isLoading: false,
    });
    mockUseAccounts.mockReturnValue({
      data: [{ id: "acct-1", name: "Prod", ibm_cloud_account_id: "abc", status: "active" }],
      isLoading: false,
    });

    renderWithProviders(<HomePage />);

    expect(screen.getByText("Operational View")).toBeInTheDocument();
  });
});
