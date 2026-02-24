import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useReplication", () => ({
  useReplicationStatus: vi.fn(),
  useTakeSnapshot: vi.fn(),
}));

import {
  useReplicationStatus,
  useTakeSnapshot,
} from "../../hooks/useReplication";
const mockUseReplicationStatus = useReplicationStatus as ReturnType<
  typeof vi.fn
>;
const mockUseTakeSnapshot = useTakeSnapshot as ReturnType<typeof vi.fn>;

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

import { ReplicationHealth } from "./ReplicationHealth";

describe("ReplicationHealth", () => {
  beforeEach(() => {
    mockUseTakeSnapshot.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
  });

  it("renders nothing when statuses is null", () => {
    mockUseReplicationStatus.mockReturnValue({ data: null });

    const { container } = renderWithProviders(<ReplicationHealth />);
    expect(container.innerHTML).toBe("");
  });

  it("renders nothing when statuses is empty", () => {
    mockUseReplicationStatus.mockReturnValue({ data: [] });

    const { container } = renderWithProviders(<ReplicationHealth />);
    expect(container.innerHTML).toBe("");
  });

  it("renders replication status list with app names", () => {
    mockUseReplicationStatus.mockReturnValue({
      data: [
        {
          application_id: "app-1",
          application_name: "Web App",
          status: "protected",
          rpo_target_hours: 4,
          rpo_actual_hours: 2,
          last_snapshot_at: "2026-01-15T10:00:00Z",
          next_snapshot_at: "2026-01-15T14:00:00Z",
        },
      ],
    });

    renderWithProviders(<ReplicationHealth />);

    expect(screen.getByText("Replication Health")).toBeInTheDocument();
    expect(screen.getByText("Web App")).toBeInTheDocument();
    expect(screen.getByText("protected")).toBeInTheDocument();
  });

  it("shows RPO info with target and actual hours", () => {
    mockUseReplicationStatus.mockReturnValue({
      data: [
        {
          application_id: "app-1",
          application_name: "API Service",
          status: "at_risk",
          rpo_target_hours: 4,
          rpo_actual_hours: 3,
          last_snapshot_at: null,
          next_snapshot_at: null,
        },
      ],
    });

    renderWithProviders(<ReplicationHealth />);

    expect(screen.getByText(/RPO: 3h \/ 4h/)).toBeInTheDocument();
    expect(screen.getByText("75%")).toBeInTheDocument();
  });

  it("shows Snapshot Now button for each entry", () => {
    mockUseReplicationStatus.mockReturnValue({
      data: [
        {
          application_id: "app-1",
          application_name: "DB Service",
          status: "protected",
          rpo_target_hours: 1,
          rpo_actual_hours: 0.5,
          last_snapshot_at: null,
          next_snapshot_at: null,
        },
      ],
    });

    renderWithProviders(<ReplicationHealth />);

    expect(screen.getByText("Snapshot Now")).toBeInTheDocument();
  });

  it("handles null rpo_actual_hours with dash", () => {
    mockUseReplicationStatus.mockReturnValue({
      data: [
        {
          application_id: "app-1",
          application_name: "New App",
          status: "protected",
          rpo_target_hours: 4,
          rpo_actual_hours: null,
          last_snapshot_at: null,
          next_snapshot_at: null,
        },
      ],
    });

    renderWithProviders(<ReplicationHealth />);

    // RPO actual should display as a dash
    expect(screen.getByText(/RPO: — \/ 4h/)).toBeInTheDocument();
  });
});
