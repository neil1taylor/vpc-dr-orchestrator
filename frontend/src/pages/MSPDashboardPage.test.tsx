import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

// Mock apiClient used directly by MSPDashboardPage
vi.mock("../api/client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

vi.mock("../components/common/ConfidenceScore", () => ({
  ConfidenceScore: ({ score }: { score: number }) => (
    <span data-testid="confidence-score">{score}%</span>
  ),
}));

import apiClient from "../api/client";
const mockGet = apiClient.get as ReturnType<typeof vi.fn>;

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

import MSPDashboardPage from "./MSPDashboardPage";

describe("MSPDashboardPage", () => {
  it("shows loading state initially", () => {
    mockGet.mockReturnValue(new Promise(() => {})); // Never resolves

    renderWithProviders(<MSPDashboardPage />);

    expect(screen.getByText("MSP Dashboard")).toBeInTheDocument();
    expect(screen.getByText("Loading dashboard...")).toBeInTheDocument();
  });

  it("renders overview summary tiles when data loads", async () => {
    mockGet.mockResolvedValue({
      data: {
        total_tenants: 5,
        total_applications: 20,
        total_resources: 100,
        average_confidence: 80,
        tenants: [
          {
            tenant_id: "t-1",
            tenant_name: "Acme Corp",
            application_count: 10,
            account_count: 2,
            resource_count: 50,
            average_confidence: 85,
            protected_count: 8,
          },
          {
            tenant_id: "t-2",
            tenant_name: "Beta Inc",
            application_count: 10,
            account_count: 1,
            resource_count: 50,
            average_confidence: 75,
            protected_count: 9,
          },
        ],
      },
    });

    renderWithProviders(<MSPDashboardPage />);

    expect(await screen.findByText("Total Tenants")).toBeInTheDocument();
    expect(screen.getByText("5")).toBeInTheDocument();
    expect(screen.getByText("Total Applications")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
    expect(screen.getByText("Total Resources")).toBeInTheDocument();
    expect(screen.getByText("100")).toBeInTheDocument();
  });

  it("renders tenant table with names", async () => {
    mockGet.mockResolvedValue({
      data: {
        total_tenants: 2,
        total_applications: 15,
        total_resources: 60,
        average_confidence: 82,
        tenants: [
          {
            tenant_id: "t-1",
            tenant_name: "Acme Corp",
            application_count: 8,
            account_count: 2,
            resource_count: 30,
            average_confidence: 85,
            protected_count: 7,
          },
        ],
      },
    });

    renderWithProviders(<MSPDashboardPage />);

    expect(await screen.findByText("Tenants")).toBeInTheDocument();
    expect(screen.getByText("Acme Corp")).toBeInTheDocument();
  });

  it("renders Add Tenant button", async () => {
    mockGet.mockResolvedValue({
      data: {
        total_tenants: 0,
        total_applications: 0,
        total_resources: 0,
        average_confidence: 0,
        tenants: [],
      },
    });

    renderWithProviders(<MSPDashboardPage />);

    expect(await screen.findByText("Add Tenant")).toBeInTheDocument();
  });

  it("renders subtitle", async () => {
    mockGet.mockResolvedValue({
      data: {
        total_tenants: 0,
        total_applications: 0,
        total_resources: 0,
        average_confidence: 0,
        tenants: [],
      },
    });

    renderWithProviders(<MSPDashboardPage />);

    expect(
      await screen.findByText(
        "Manage tenants and view aggregated metrics",
      ),
    ).toBeInTheDocument();
  });
});
