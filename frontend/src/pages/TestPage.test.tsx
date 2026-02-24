import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useApplications", () => ({
  useApplications: vi.fn(),
}));

vi.mock("../hooks/useTesting", () => ({
  useTests: vi.fn(),
  useRunSandboxTest: vi.fn(),
  useTestSchedules: vi.fn(),
  useCreateTestSchedule: vi.fn(),
  useDeleteTestSchedule: vi.fn(),
  useUpdateTestSchedule: vi.fn(),
}));

vi.mock("../components/testing/DrillWizard", () => ({
  DrillWizard: () => <div data-testid="drill-wizard" />,
}));

import { useApplications } from "../hooks/useApplications";
import {
  useTests,
  useRunSandboxTest,
  useTestSchedules,
  useCreateTestSchedule,
  useDeleteTestSchedule,
  useUpdateTestSchedule,
} from "../hooks/useTesting";

const mockUseApplications = useApplications as ReturnType<typeof vi.fn>;
const mockUseTests = useTests as ReturnType<typeof vi.fn>;
const mockUseRunSandboxTest = useRunSandboxTest as ReturnType<typeof vi.fn>;
const mockUseTestSchedules = useTestSchedules as ReturnType<typeof vi.fn>;
const mockUseCreateTestSchedule = useCreateTestSchedule as ReturnType<typeof vi.fn>;
const mockUseDeleteTestSchedule = useDeleteTestSchedule as ReturnType<typeof vi.fn>;
const mockUseUpdateTestSchedule = useUpdateTestSchedule as ReturnType<typeof vi.fn>;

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

import TestPage from "./TestPage";

describe("TestPage", () => {
  beforeEach(() => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          { id: "app-1", name: "Web App" },
          { id: "app-2", name: "API Service" },
        ],
        total: 2,
      },
    });
    mockUseTests.mockReturnValue({ data: null, isLoading: false });
    mockUseRunSandboxTest.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isSuccess: false,
      isError: false,
      error: null,
    });
    mockUseTestSchedules.mockReturnValue({ data: null, isLoading: false });
    mockUseCreateTestSchedule.mockReturnValue({ mutate: vi.fn() });
    mockUseDeleteTestSchedule.mockReturnValue({ mutate: vi.fn() });
    mockUseUpdateTestSchedule.mockReturnValue({ mutate: vi.fn() });
  });

  it("renders page heading", () => {
    renderWithProviders(<TestPage />);

    expect(screen.getByText("DR Tests")).toBeInTheDocument();
    expect(
      screen.getByText("Validate your disaster recovery readiness"),
    ).toBeInTheDocument();
  });

  it("renders test tabs", () => {
    renderWithProviders(<TestPage />);

    expect(screen.getByText("Run Test")).toBeInTheDocument();
    expect(screen.getByText("Test History")).toBeInTheDocument();
    expect(screen.getByText("Schedules")).toBeInTheDocument();
    expect(screen.getByText("Drills")).toBeInTheDocument();
  });

  it("renders sandbox test section", () => {
    renderWithProviders(<TestPage />);

    // "Run Sandbox Test" appears as both heading and button
    expect(screen.getAllByText("Run Sandbox Test").length).toBeGreaterThanOrEqual(1);
    expect(
      screen.getByText(/non-destructive sandbox test/),
    ).toBeInTheDocument();
  });

  it("renders application dropdown", () => {
    renderWithProviders(<TestPage />);

    // Multiple elements match "Select Application" (label + select)
    expect(screen.getAllByText(/Select Application/).length).toBeGreaterThan(0);
  });

  it("renders Run Sandbox Test button", () => {
    renderWithProviders(<TestPage />);

    const buttons = screen.getAllByRole("button").filter(
      (btn) => btn.textContent?.includes("Run Sandbox Test"),
    );
    expect(buttons.length).toBeGreaterThan(0);
  });

  it("disables Run Sandbox Test button when no app is selected", () => {
    renderWithProviders(<TestPage />);

    const buttons = screen.getAllByRole("button").filter(
      (btn) => btn.textContent?.includes("Run Sandbox Test"),
    );
    expect(buttons[0]).toBeDisabled();
  });
});
