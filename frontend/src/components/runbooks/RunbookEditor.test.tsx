import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useRunbooks", () => ({
  useUpdateRunbook: vi.fn(),
}));

import { useUpdateRunbook } from "../../hooks/useRunbooks";
const mockUseUpdateRunbook = useUpdateRunbook as ReturnType<typeof vi.fn>;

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

import { RunbookEditor } from "./RunbookEditor";

describe("RunbookEditor", () => {
  beforeEach(() => {
    mockUseUpdateRunbook.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
  });

  it("renders the runbook name as heading", () => {
    const runbook = {
      id: "rb-1",
      application_id: "app-1",
      name: "Standard Failover",
      description: "Default recovery runbook",
      steps_json: "[]",
      is_default: true,
    };

    renderWithProviders(<RunbookEditor runbook={runbook} />);

    expect(screen.getByText("Standard Failover")).toBeInTheDocument();
  });

  it("shows empty state when no steps", () => {
    const runbook = {
      id: "rb-1",
      application_id: "app-1",
      name: "Empty Runbook",
      description: "",
      steps_json: "[]",
      is_default: false,
    };

    renderWithProviders(<RunbookEditor runbook={runbook} />);

    expect(
      screen.getByText(
        /No steps added yet/,
      ),
    ).toBeInTheDocument();
  });

  it("renders step table when steps exist", () => {
    const runbook = {
      id: "rb-1",
      application_id: "app-1",
      name: "Recovery Plan",
      description: "",
      steps_json: JSON.stringify([
        {
          step_id: "step-1",
          name: "DNS Update",
          action: "dns_update",
          order: 1,
          params: {},
        },
        {
          step_id: "step-2",
          name: "Health Check",
          action: "health_check",
          order: 2,
          params: {},
        },
      ]),
      is_default: false,
    };

    renderWithProviders(<RunbookEditor runbook={runbook} />);

    expect(screen.getAllByText("DNS Update").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Health Check").length).toBeGreaterThan(0);
  });

  it("renders Add Step and Save buttons", () => {
    const runbook = {
      id: "rb-1",
      application_id: "app-1",
      name: "Runbook",
      description: "",
      steps_json: "[]",
      is_default: false,
    };

    renderWithProviders(<RunbookEditor runbook={runbook} />);

    expect(screen.getByText("Add Step")).toBeInTheDocument();
    expect(screen.getByText("Save")).toBeInTheDocument();
  });

  it("handles malformed steps_json gracefully", () => {
    const runbook = {
      id: "rb-1",
      application_id: "app-1",
      name: "Bad Data Runbook",
      description: "",
      steps_json: "not-valid-json",
      is_default: false,
    };

    renderWithProviders(<RunbookEditor runbook={runbook} />);

    expect(
      screen.getByText(/No steps added yet/),
    ).toBeInTheDocument();
  });
});
