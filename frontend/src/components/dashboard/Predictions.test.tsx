import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

// Mock the apiClient used internally by the Predictions component
vi.mock("../../api/client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

import apiClient from "../../api/client";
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

import { Predictions } from "./Predictions";

describe("Predictions", () => {
  it("shows loading state initially", () => {
    mockGet.mockReturnValue(new Promise(() => {})); // Never resolves

    renderWithProviders(<Predictions />);

    expect(screen.getByText("Loading predictions...")).toBeInTheDocument();
  });

  it("renders empty state when no predictions", async () => {
    mockGet.mockResolvedValue({ data: [] });

    renderWithProviders(<Predictions />);

    expect(
      await screen.findByText("No active predictions"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "All systems are operating within normal parameters.",
      ),
    ).toBeInTheDocument();
  });

  it("renders predictions grouped by type with probability", async () => {
    mockGet.mockResolvedValue({
      data: [
        {
          id: "pred-1",
          application_id: "app-1",
          resource_id: null,
          prediction_type: "rpo_breach",
          probability: 0.85,
          predicted_at: "2026-02-01T00:00:00Z",
          confidence: 0.9,
          factors: JSON.stringify(["High change rate", "Delayed snapshots"]),
          recommendation: "Consider increasing snapshot frequency",
          resolved: false,
          created_at: "2026-01-30T00:00:00Z",
        },
        {
          id: "pred-2",
          application_id: "app-2",
          resource_id: null,
          prediction_type: "capacity_exhaustion",
          probability: 0.55,
          predicted_at: "2026-02-10T00:00:00Z",
          confidence: 0.7,
          factors: JSON.stringify(["Storage growing rapidly"]),
          recommendation: "Review storage allocation",
          resolved: false,
          created_at: "2026-01-30T00:00:00Z",
        },
      ],
    });

    renderWithProviders(<Predictions />);

    expect(await screen.findByText("Predictions")).toBeInTheDocument();
    expect(screen.getByText("2 active")).toBeInTheDocument();
    expect(screen.getByText("RPO Breach Risk")).toBeInTheDocument();
    expect(screen.getByText("Capacity Exhaustion")).toBeInTheDocument();
    expect(screen.getByText("85%")).toBeInTheDocument();
    expect(screen.getByText("55%")).toBeInTheDocument();
  });

  it("shows recommendation text for predictions", async () => {
    mockGet.mockResolvedValue({
      data: [
        {
          id: "pred-1",
          application_id: null,
          resource_id: null,
          prediction_type: "snapshot_failure",
          probability: 0.3,
          predicted_at: "2026-02-01T00:00:00Z",
          confidence: 0.6,
          factors: "[]",
          recommendation: "Monitor snapshot health closely",
          resolved: false,
          created_at: "2026-01-30T00:00:00Z",
        },
      ],
    });

    renderWithProviders(<Predictions />);

    expect(
      await screen.findByText("Monitor snapshot health closely"),
    ).toBeInTheDocument();
  });
});
