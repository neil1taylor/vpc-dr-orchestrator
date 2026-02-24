import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useApplications", () => ({
  useApplications: vi.fn(),
}));

import { useApplications } from "../../hooks/useApplications";
const mockUseApplications = useApplications as ReturnType<typeof vi.fn>;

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

import { ConfidenceDashboard } from "./ConfidenceDashboard";

describe("ConfidenceDashboard", () => {
  it("renders nothing when there are no apps", () => {
    mockUseApplications.mockReturnValue({
      data: { items: [], total: 0, page: 1, page_size: 20 },
    });

    const { container } = renderWithProviders(<ConfidenceDashboard />);
    expect(container.innerHTML).toBe("");
  });

  it("renders app names and confidence scores", () => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          {
            id: "app-1",
            name: "Web App",
            tier: "essential",
            confidence_score: 85,
            status: "protected",
            source_region: "us-south",
            target_region: "us-east",
          },
          {
            id: "app-2",
            name: "API Service",
            tier: "business",
            confidence_score: 45,
            status: "at_risk",
            source_region: "eu-gb",
            target_region: "eu-de",
          },
        ],
        total: 2,
        page: 1,
        page_size: 20,
      },
    });

    renderWithProviders(<ConfidenceDashboard />);

    expect(screen.getByText("DR Confidence")).toBeInTheDocument();
    expect(screen.getByText("Web App")).toBeInTheDocument();
    expect(screen.getByText("API Service")).toBeInTheDocument();
    expect(screen.getByText("85%")).toBeInTheDocument();
    expect(screen.getByText("45%")).toBeInTheDocument();
  });

  it("shows tier labels for each app", () => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          {
            id: "app-1",
            name: "Web App",
            tier: "essential",
            confidence_score: 90,
            status: "protected",
            source_region: "us-south",
            target_region: "us-east",
          },
        ],
        total: 1,
        page: 1,
        page_size: 20,
      },
    });

    renderWithProviders(<ConfidenceDashboard />);

    expect(screen.getByText(/Essential tier/)).toBeInTheDocument();
  });

  it("shows overall average confidence score", () => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          {
            id: "app-1",
            name: "App A",
            tier: "essential",
            confidence_score: 80,
            status: "protected",
            source_region: "us-south",
            target_region: "us-east",
          },
          {
            id: "app-2",
            name: "App B",
            tier: "business",
            confidence_score: 60,
            status: "protected",
            source_region: "us-south",
            target_region: "us-east",
          },
        ],
        total: 2,
        page: 1,
        page_size: 20,
      },
    });

    renderWithProviders(<ConfidenceDashboard />);

    // Average of 80 and 60 is 70
    expect(screen.getByText(/Overall: 70%/)).toBeInTheDocument();
  });

  it("shows status text based on confidence score", () => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          {
            id: "app-1",
            name: "Low App",
            tier: "essential",
            confidence_score: 20,
            status: "at_risk",
            source_region: "us-south",
            target_region: "us-east",
          },
        ],
        total: 1,
        page: 1,
        page_size: 20,
      },
    });

    renderWithProviders(<ConfidenceDashboard />);

    expect(screen.getByText(/Needs immediate attention/)).toBeInTheDocument();
  });
});
