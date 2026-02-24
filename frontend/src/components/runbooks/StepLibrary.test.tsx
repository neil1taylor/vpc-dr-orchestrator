import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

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

import { StepLibrary } from "./StepLibrary";

describe("StepLibrary", () => {
  const defaultProps = {
    open: true,
    onClose: vi.fn(),
    onAddStep: vi.fn(),
  };

  it("renders the modal when open", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    expect(screen.getByText("Step Library")).toBeInTheDocument();
    expect(
      screen.getByText("Add a step to your runbook"),
    ).toBeInTheDocument();
  });

  it("renders category tabs including All", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    expect(screen.getByText("All")).toBeInTheDocument();
    expect(screen.getByText("Networking")).toBeInTheDocument();
    expect(screen.getByText("Validation")).toBeInTheDocument();
    expect(screen.getByText("Recovery")).toBeInTheDocument();
    // "Notification" and "Control" may appear multiple times (tab + step list)
    expect(screen.getAllByText("Notification").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Control").length).toBeGreaterThanOrEqual(1);
  });

  it("renders all builtin step names in the All tab", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    // Steps appear in the All tab and potentially in their category tab panels
    // Use getAllByText since they may appear multiple times
    expect(screen.getAllByText("DNS Update").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("LB Activate").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Health Check").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Script (via Agent)").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Wait").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("Approval Gate").length).toBeGreaterThanOrEqual(1);
  });

  it("renders step descriptions", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    // Descriptions also appear in both "All" and category tabs
    expect(
      screen.getAllByText(
        "Update DNS records to point to the target region endpoints.",
      ).length,
    ).toBeGreaterThanOrEqual(1);
    expect(
      screen.getAllByText(
        "Run health checks against recovered resources to verify availability.",
      ).length,
    ).toBeGreaterThanOrEqual(1);
  });

  it("renders Add buttons for each step", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    // Each step in each tab panel should have an Add button
    const addButtons = screen.getAllByText("Add");
    expect(addButtons.length).toBeGreaterThanOrEqual(7);
  });

  it("renders modal heading and label", () => {
    renderWithProviders(<StepLibrary {...defaultProps} />);

    expect(screen.getByText("Step Library")).toBeInTheDocument();
    expect(screen.getByText("Add a step to your runbook")).toBeInTheDocument();
  });
});
