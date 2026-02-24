import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useRunbooks", () => ({
  useRunbooks: vi.fn(),
  useCreateRunbook: vi.fn(),
  useUpdateRunbook: vi.fn(),
}));

vi.mock("../hooks/useApplications", () => ({
  useApplications: vi.fn(),
}));

vi.mock("../components/runbooks/RunbookEditor", () => ({
  RunbookEditor: () => <div data-testid="runbook-editor" />,
}));

import { useRunbooks, useCreateRunbook } from "../hooks/useRunbooks";
import { useApplications } from "../hooks/useApplications";

const mockUseRunbooks = useRunbooks as ReturnType<typeof vi.fn>;
const mockUseCreateRunbook = useCreateRunbook as ReturnType<typeof vi.fn>;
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

import RunbooksPage from "./RunbooksPage";

describe("RunbooksPage", () => {
  beforeEach(() => {
    mockUseCreateRunbook.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          { id: "app-1", name: "Web App" },
          { id: "app-2", name: "API Service" },
        ],
        total: 2,
      },
    });
  });

  it("renders page heading", () => {
    mockUseRunbooks.mockReturnValue({ data: null, isLoading: false });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByText("Runbooks")).toBeInTheDocument();
    expect(
      screen.getByText("Recovery runbooks and step sequences"),
    ).toBeInTheDocument();
  });

  it("shows loading state", () => {
    mockUseRunbooks.mockReturnValue({ data: null, isLoading: true });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByText("Loading runbooks...")).toBeInTheDocument();
  });

  it("shows empty state when no runbooks", () => {
    mockUseRunbooks.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByText("No runbooks yet")).toBeInTheDocument();
  });

  it("renders runbook table when data available", () => {
    mockUseRunbooks.mockReturnValue({
      data: [
        {
          id: "rb-1",
          application_id: "app-1",
          name: "Standard Failover",
          description: "Default recovery",
          steps_json: JSON.stringify([
            { step_id: "s1", name: "DNS", action: "dns_update", order: 1, params: {} },
            { step_id: "s2", name: "Check", action: "health_check", order: 2, params: {} },
          ]),
          is_default: true,
        },
        {
          id: "rb-2",
          application_id: "app-1",
          name: "Quick Recovery",
          description: "Fast track",
          steps_json: "[]",
          is_default: false,
        },
      ],
      isLoading: false,
    });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByText("Standard Failover")).toBeInTheDocument();
    expect(screen.getByText("Quick Recovery")).toBeInTheDocument();
  });

  it("renders Application filter dropdown", () => {
    mockUseRunbooks.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByLabelText("Application")).toBeInTheDocument();
  });

  it("renders Create Runbook button", () => {
    mockUseRunbooks.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getAllByText("Create Runbook").length).toBeGreaterThan(0);
  });

  it("shows default tag for default runbook", () => {
    mockUseRunbooks.mockReturnValue({
      data: [
        {
          id: "rb-1",
          application_id: "app-1",
          name: "Default Plan",
          description: "",
          steps_json: "[]",
          is_default: true,
        },
      ],
      isLoading: false,
    });

    renderWithProviders(<RunbooksPage />);

    expect(screen.getByText("Default")).toBeInTheDocument();
  });
});
