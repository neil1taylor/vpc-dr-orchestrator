import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useDashboard", () => ({
  useExecutiveReport: vi.fn(),
  useComplianceEntries: vi.fn(),
  useCostSummary: vi.fn(),
  useCostTrend: vi.fn(),
  useGenerateReport: vi.fn(),
}));

vi.mock("../components/dashboard/CostBreakdown", () => ({
  CostBreakdown: () => <div data-testid="cost-breakdown" />,
}));

vi.mock("../components/dashboard/CostRecommendations", () => ({
  CostRecommendations: () => <div data-testid="cost-recommendations" />,
}));

import {
  useExecutiveReport,
  useComplianceEntries,
  useCostSummary,
  useCostTrend,
  useGenerateReport,
} from "../hooks/useDashboard";

const mockUseExecutiveReport = useExecutiveReport as ReturnType<typeof vi.fn>;
const mockUseComplianceEntries = useComplianceEntries as ReturnType<typeof vi.fn>;
const mockUseCostSummary = useCostSummary as ReturnType<typeof vi.fn>;
const mockUseCostTrend = useCostTrend as ReturnType<typeof vi.fn>;
const mockUseGenerateReport = useGenerateReport as ReturnType<typeof vi.fn>;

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

import ReportsPage from "./ReportsPage";

describe("ReportsPage", () => {
  beforeEach(() => {
    mockUseGenerateReport.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isSuccess: false,
      isError: false,
      error: null,
    });
    mockUseCostSummary.mockReturnValue({ data: null });
    mockUseCostTrend.mockReturnValue({ data: null });
  });

  it("renders page heading", () => {
    mockUseExecutiveReport.mockReturnValue({ data: null, isLoading: false });
    mockUseComplianceEntries.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<ReportsPage />);

    expect(screen.getByText("Reports")).toBeInTheDocument();
    expect(
      screen.getByText("Compliance, analytics, and cost reporting"),
    ).toBeInTheDocument();
  });

  it("renders report tabs", () => {
    mockUseExecutiveReport.mockReturnValue({ data: null, isLoading: false });
    mockUseComplianceEntries.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<ReportsPage />);

    expect(screen.getByText("Executive")).toBeInTheDocument();
    expect(screen.getByText("Compliance")).toBeInTheDocument();
    expect(screen.getByText("Cost")).toBeInTheDocument();
  });

  it("renders Generate Report button", () => {
    mockUseExecutiveReport.mockReturnValue({ data: null, isLoading: false });
    mockUseComplianceEntries.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<ReportsPage />);

    expect(screen.getByText("Generate Report")).toBeInTheDocument();
  });

  it("shows loading state for executive report", () => {
    mockUseExecutiveReport.mockReturnValue({ data: null, isLoading: true });
    mockUseComplianceEntries.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<ReportsPage />);

    expect(
      screen.getByText("Loading executive summary..."),
    ).toBeInTheDocument();
  });

  it("renders executive report data when available", () => {
    mockUseExecutiveReport.mockReturnValue({
      data: {
        overall_readiness: 85,
        total_applications: 10,
        protected_count: 8,
        at_risk_count: 2,
        average_confidence: 78,
        total_tests_run: 15,
        tests_passed: 13,
        mean_rto_hours: 2.5,
        mean_rpo_hours: 3.0,
      },
      isLoading: false,
    });
    mockUseComplianceEntries.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<ReportsPage />);

    expect(screen.getByText("Overall DR Readiness")).toBeInTheDocument();
    expect(screen.getByText("85%")).toBeInTheDocument();
    expect(screen.getByText("Total Applications")).toBeInTheDocument();
    expect(screen.getByText("10")).toBeInTheDocument();
  });
});
