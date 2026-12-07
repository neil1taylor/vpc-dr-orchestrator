import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useApplications", () => ({
  useApplication: vi.fn(),
}));

vi.mock("../hooks/useResources", () => ({
  useResources: vi.fn(),
  useAssignResources: vi.fn(),
  useUnassignResource: vi.fn(),
}));

vi.mock("../hooks/useReplication", () => ({
  useAppReplicationStatus: vi.fn(),
  useCreateSchedule: vi.fn(),
  useTakeSnapshot: vi.fn(),
}));

vi.mock("../hooks/useDashboard", () => ({
  useApplicationCost: vi.fn(),
}));

vi.mock("../components/discovery/DiscoveryPanel", () => ({
  DiscoveryPanel: () => <div data-testid="discovery-panel" />,
}));

vi.mock("../components/applications/TopologyDiagram", () => ({
  TopologyDiagram: () => <div data-testid="topology-diagram" />,
}));

vi.mock("../components/applications/DriftStatus", () => ({
  DriftStatus: () => <span data-testid="drift-status">No drift</span>,
}));

vi.mock("../components/applications/CriticalTierSetup", () => ({
  CriticalTierSetup: () => <div data-testid="critical-tier-setup" />,
}));

vi.mock("../components/applications/K8sClusterProtection", () => ({
  K8sClusterProtection: () => <div data-testid="k8s-cluster-protection" />,
}));

import { useApplication } from "../hooks/useApplications";
import { useResources, useAssignResources, useUnassignResource } from "../hooks/useResources";
import {
  useAppReplicationStatus,
  useCreateSchedule,
  useTakeSnapshot,
} from "../hooks/useReplication";
import { useApplicationCost } from "../hooks/useDashboard";

const mockUseApplication = useApplication as ReturnType<typeof vi.fn>;
const mockUseResources = useResources as ReturnType<typeof vi.fn>;
const mockUseAssignResources = useAssignResources as ReturnType<typeof vi.fn>;
const mockUseUnassignResource = useUnassignResource as ReturnType<typeof vi.fn>;
const mockUseAppReplicationStatus = useAppReplicationStatus as ReturnType<typeof vi.fn>;
const mockUseCreateSchedule = useCreateSchedule as ReturnType<typeof vi.fn>;
const mockUseTakeSnapshot = useTakeSnapshot as ReturnType<typeof vi.fn>;
const mockUseApplicationCost = useApplicationCost as ReturnType<typeof vi.fn>;

function renderWithProviders(ui: ReactNode, initialRoute = "/applications/app-1") {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <Routes>
          <Route path="/applications/:id" element={ui} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

import ApplicationDetailPage from "./ApplicationDetailPage";

describe("ApplicationDetailPage", () => {
  beforeEach(() => {
    mockUseAssignResources.mockReturnValue({ mutate: vi.fn() });
    mockUseUnassignResource.mockReturnValue({ mutate: vi.fn() });
    mockUseCreateSchedule.mockReturnValue({ mutate: vi.fn(), isPending: false });
    mockUseTakeSnapshot.mockReturnValue({ mutate: vi.fn(), isPending: false });
    mockUseApplicationCost.mockReturnValue({ data: null });
  });

  it("shows loading state", () => {
    mockUseApplication.mockReturnValue({ data: null, isLoading: true });
    mockUseResources.mockReturnValue({ data: null });
    mockUseAppReplicationStatus.mockReturnValue({ data: null });

    renderWithProviders(<ApplicationDetailPage />);

    expect(screen.getByText("Loading application...")).toBeInTheDocument();
  });

  it("shows not found when app is null", () => {
    mockUseApplication.mockReturnValue({ data: null, isLoading: false });
    mockUseResources.mockReturnValue({ data: null });
    mockUseAppReplicationStatus.mockReturnValue({ data: null });

    renderWithProviders(<ApplicationDetailPage />);

    expect(screen.getByText("Application Not Found")).toBeInTheDocument();
  });

  it("renders app name and tabs when data is available", () => {
    mockUseApplication.mockReturnValue({
      data: {
        id: "app-1",
        name: "Production Web App",
        description: "Main web application",
        tier: "business",
        status: "protected",
        source_region: "us-south",
        target_region: "us-east",
        account_id: "acct-1",
        confidence_score: 85,
      },
      isLoading: false,
    });
    mockUseResources.mockReturnValue({
      data: { items: [], total: 0, page: 1, page_size: 100 },
    });
    mockUseAppReplicationStatus.mockReturnValue({ data: null });

    renderWithProviders(<ApplicationDetailPage />);

    expect(screen.getByText("Production Web App")).toBeInTheDocument();
    expect(screen.getByText("Overview")).toBeInTheDocument();
    expect(screen.getByText("Replication")).toBeInTheDocument();
    expect(screen.getByText("Topology")).toBeInTheDocument();
    expect(screen.getByText("Kubernetes")).toBeInTheDocument();
  });

  it("shows Standby tab for critical tier", () => {
    mockUseApplication.mockReturnValue({
      data: {
        id: "app-1",
        name: "Critical App",
        description: "",
        tier: "critical",
        status: "protected",
        source_region: "us-south",
        target_region: "us-east",
        account_id: "acct-1",
        confidence_score: 95,
      },
      isLoading: false,
    });
    mockUseResources.mockReturnValue({
      data: { items: [], total: 0, page: 1, page_size: 100 },
    });
    mockUseAppReplicationStatus.mockReturnValue({ data: null });

    renderWithProviders(<ApplicationDetailPage />);

    expect(screen.getByText("Standby")).toBeInTheDocument();
  });

  it("shows tier label in overview", () => {
    mockUseApplication.mockReturnValue({
      data: {
        id: "app-1",
        name: "Business App",
        description: "",
        tier: "business",
        status: "protected",
        source_region: "us-south",
        target_region: "us-east",
        account_id: "acct-1",
        confidence_score: 75,
      },
      isLoading: false,
    });
    mockUseResources.mockReturnValue({
      data: { items: [], total: 0, page: 1, page_size: 100 },
    });
    mockUseAppReplicationStatus.mockReturnValue({ data: null });

    renderWithProviders(<ApplicationDetailPage />);

    expect(screen.getByText(/RPO: 1-4h/)).toBeInTheDocument();
  });
});
