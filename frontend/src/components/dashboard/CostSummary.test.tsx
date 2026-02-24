import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useDashboard", () => ({
  useCostSummary: vi.fn(),
}));

import { useCostSummary } from "../../hooks/useDashboard";
const mockUseCostSummary = useCostSummary as ReturnType<typeof vi.fn>;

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

import { CostSummary } from "./CostSummary";

describe("CostSummary", () => {
  it("renders nothing when loading", () => {
    mockUseCostSummary.mockReturnValue({ data: null, isLoading: true });

    const { container } = renderWithProviders(<CostSummary />);
    expect(container.innerHTML).toBe("");
  });

  it("renders nothing when costData is null", () => {
    mockUseCostSummary.mockReturnValue({ data: null, isLoading: false });

    const { container } = renderWithProviders(<CostSummary />);
    expect(container.innerHTML).toBe("");
  });

  it("renders cost data with total monthly cost", () => {
    mockUseCostSummary.mockReturnValue({
      data: {
        total_monthly: 250.0,
        currency: "USD",
        application_costs: [
          {
            application_id: "app-1",
            application_name: "Web App",
            tier: "essential",
            total_monthly: 150.0,
            breakdown: {
              snapshot_storage: {
                description: "Snapshot storage",
                monthly: 100.0,
              },
              cross_region_transfer: {
                description: "Cross-region transfer",
                monthly: 50.0,
              },
            },
          },
        ],
      },
      isLoading: false,
    });

    renderWithProviders(<CostSummary />);

    expect(screen.getByText("DR Cost Estimate")).toBeInTheDocument();
    expect(screen.getByText("Web App")).toBeInTheDocument();
    expect(screen.getByText(/Essential/)).toBeInTheDocument();
  });

  it("renders multiple application costs", () => {
    mockUseCostSummary.mockReturnValue({
      data: {
        total_monthly: 500.0,
        currency: "USD",
        application_costs: [
          {
            application_id: "app-1",
            application_name: "Web App",
            tier: "essential",
            total_monthly: 200.0,
            breakdown: {},
          },
          {
            application_id: "app-2",
            application_name: "API Service",
            tier: "business",
            total_monthly: 300.0,
            breakdown: {},
          },
        ],
      },
      isLoading: false,
    });

    renderWithProviders(<CostSummary />);

    expect(screen.getByText("Web App")).toBeInTheDocument();
    expect(screen.getByText("API Service")).toBeInTheDocument();
  });
});
