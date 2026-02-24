import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

// Mock apiClient used directly by CriticalTierSetup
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

import { CriticalTierSetup } from "./CriticalTierSetup";

describe("CriticalTierSetup", () => {
  it("shows loading state initially", () => {
    mockGet.mockReturnValue(new Promise(() => {})); // Never resolves

    renderWithProviders(
      <CriticalTierSetup applicationId="app-1" tier="critical" />,
    );

    expect(
      screen.getByText("Loading standby status..."),
    ).toBeInTheDocument();
  });

  it("renders critical tier heading and provision button when no standby", async () => {
    // Simulate 404 - no standby configured
    mockGet.mockRejectedValue({ response: { status: 404 } });

    renderWithProviders(
      <CriticalTierSetup applicationId="app-1" tier="critical" />,
    );

    expect(
      await screen.findByText("Critical Tier Setup"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Provision a full standby infrastructure (stopped) for rapid failover.",
      ),
    ).toBeInTheDocument();
    expect(
      screen.getByText("No standby environment configured"),
    ).toBeInTheDocument();
    expect(screen.getByText("Provision Standby")).toBeInTheDocument();
  });

  it("renders always_on tier heading", async () => {
    mockGet.mockRejectedValue({ response: { status: 404 } });

    renderWithProviders(
      <CriticalTierSetup applicationId="app-1" tier="always_on" />,
    );

    expect(
      await screen.findByText("Always On Tier Setup"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Provision and maintain a fully running standby environment for near-zero RPO.",
      ),
    ).toBeInTheDocument();
  });

  it("renders standby resources when provisioned", async () => {
    mockGet.mockResolvedValue({
      data: {
        application_id: "app-1",
        overall_status: "provisioned",
        current_step: 5,
        resources: [
          {
            id: "res-1",
            resource_name: "web-server-standby",
            resource_type: "vsi",
            source_crn: "crn:source:1",
            standby_crn: "crn:standby:1",
            status: "provisioned",
            last_synced_at: null,
            error_message: null,
          },
        ],
      },
    });

    renderWithProviders(
      <CriticalTierSetup applicationId="app-1" tier="critical" />,
    );

    expect(
      await screen.findByText("web-server-standby"),
    ).toBeInTheDocument();
    expect(screen.getByText("Provisioned")).toBeInTheDocument();
    expect(screen.getByText("Standby ready")).toBeInTheDocument();
  });
});
