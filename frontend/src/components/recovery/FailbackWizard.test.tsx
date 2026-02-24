import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../api/client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
  },
}));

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

import { FailbackWizard } from "./FailbackWizard";

describe("FailbackWizard", () => {
  const defaultProps = {
    applicationId: "app-1",
    recoveryEventId: "event-1",
    onComplete: vi.fn(),
  };

  it("renders the wizard heading and description", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    expect(screen.getByText("Failback Wizard")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Safely return workloads to the original source environment after a DR event.",
      ),
    ).toBeInTheDocument();
  });

  it("renders progress step labels", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    expect(screen.getByText("Confirm Source")).toBeInTheDocument();
    expect(screen.getByText("Reverse Replication")).toBeInTheDocument();
    expect(screen.getByText("Verify Sync")).toBeInTheDocument();
    // "Execute Failback" appears both in ProgressStep and Modal heading
    expect(screen.getAllByText("Execute Failback").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Confirm Complete")).toBeInTheDocument();
  });

  it("shows first step content by default", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    expect(
      screen.getByText("Step 1: Confirm Source"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Verify that the original source environment is healthy and ready to receive traffic.",
      ),
    ).toBeInTheDocument();
  });

  it("renders action button for first step", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    expect(
      screen.getByText("Confirm Source Ready"),
    ).toBeInTheDocument();
  });

  it("shows Back button which is disabled on first step", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    const backButton = screen.getByText("Back").closest("button");
    expect(backButton).toBeInTheDocument();
    expect(backButton).toBeDisabled();
  });

  it("shows Cancel button", () => {
    renderWithProviders(<FailbackWizard {...defaultProps} />);

    // "Cancel" appears in both the wizard button and a modal button text
    const cancelButtons = screen.getAllByText("Cancel");
    expect(cancelButtons.length).toBeGreaterThanOrEqual(1);
  });
});
