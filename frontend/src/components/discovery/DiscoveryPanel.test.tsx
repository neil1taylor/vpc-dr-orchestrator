import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useSettings", () => ({
  useAccounts: vi.fn(),
  useRegions: vi.fn(),
}));

vi.mock("../../hooks/useDiscovery", () => ({
  useStartScan: vi.fn(),
  useScanStatus: vi.fn(),
}));

vi.mock("../../api/discovery", () => ({
  discoveryApi: {
    suggestGroupings: vi.fn(),
  },
}));

import { useAccounts, useRegions } from "../../hooks/useSettings";
import { useStartScan, useScanStatus } from "../../hooks/useDiscovery";

const mockUseAccounts = useAccounts as ReturnType<typeof vi.fn>;
const mockUseRegions = useRegions as ReturnType<typeof vi.fn>;
const mockUseStartScan = useStartScan as ReturnType<typeof vi.fn>;
const mockUseScanStatus = useScanStatus as ReturnType<typeof vi.fn>;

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

import { DiscoveryPanel } from "./DiscoveryPanel";

describe("DiscoveryPanel", () => {
  beforeEach(() => {
    mockUseAccounts.mockReturnValue({
      data: [
        { id: "acct-1", name: "Production", ibm_cloud_account_id: "abc123", status: "active" },
      ],
    });
    mockUseRegions.mockReturnValue({ data: null });
    mockUseStartScan.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
      error: null,
    });
    mockUseScanStatus.mockReturnValue({ data: null });
  });

  it("renders Account and Region selects", () => {
    renderWithProviders(<DiscoveryPanel />);

    expect(screen.getByLabelText("Account")).toBeInTheDocument();
    expect(screen.getByLabelText("Region")).toBeInTheDocument();
  });

  it("renders Scan button", () => {
    renderWithProviders(<DiscoveryPanel />);

    expect(screen.getByText("Scan")).toBeInTheDocument();
  });

  it("disables Scan button when no account or region selected", () => {
    renderWithProviders(<DiscoveryPanel />);

    const scanButton = screen.getByText("Scan").closest("button");
    expect(scanButton).toBeDisabled();
  });

  it("shows scanning loading indicator when scan is in progress", () => {
    mockUseStartScan.mockReturnValue({
      mutate: vi.fn(),
      isPending: true,
      isError: false,
      error: null,
    });

    renderWithProviders(<DiscoveryPanel />);

    expect(
      screen.getByText("Scanning VPC resources..."),
    ).toBeInTheDocument();
  });

  it("renders resource table when scan completes with resources", () => {
    mockUseScanStatus.mockReturnValue({
      data: {
        scan_id: "scan-1",
        status: "completed",
        resources_found: 2,
        resources: [
          {
            id: "r-1",
            crn: "crn:1",
            name: "web-vsi",
            resource_type: "vsi",
            region: "us-south",
            vpc_id: "vpc-1",
            status: "running",
            application_id: null,
            account_id: "acct-1",
          },
          {
            id: "r-2",
            crn: "crn:2",
            name: "main-vpc",
            resource_type: "vpc",
            region: "us-south",
            vpc_id: "vpc-1",
            status: "active",
            application_id: null,
            account_id: "acct-1",
          },
        ],
      },
    });

    renderWithProviders(<DiscoveryPanel />);

    expect(screen.getByText("2 resources discovered")).toBeInTheDocument();
    expect(screen.getByText("web-vsi")).toBeInTheDocument();
    expect(screen.getByText("main-vpc")).toBeInTheDocument();
  });

  it("shows no resources found notification when scan completes empty", () => {
    mockUseScanStatus.mockReturnValue({
      data: {
        scan_id: "scan-1",
        status: "completed",
        resources_found: 0,
        resources: [],
      },
    });

    renderWithProviders(<DiscoveryPanel />);

    expect(screen.getByText("No resources found")).toBeInTheDocument();
  });
});
