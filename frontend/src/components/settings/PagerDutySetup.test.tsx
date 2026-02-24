import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../api/client", () => ({
  default: {
    post: vi.fn(),
    put: vi.fn(),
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

import { PagerDutySetup } from "./PagerDutySetup";

describe("PagerDutySetup", () => {
  it("renders form heading and description", () => {
    renderWithProviders(<PagerDutySetup />);

    expect(screen.getByText("PagerDuty Integration")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Connect PagerDuty to receive incident alerts for DR events.",
      ),
    ).toBeInTheDocument();
  });

  it("renders service name input", () => {
    renderWithProviders(<PagerDutySetup />);

    expect(screen.getByLabelText("Service name")).toBeInTheDocument();
  });

  it("renders integration key input", () => {
    renderWithProviders(<PagerDutySetup />);

    expect(
      screen.getByLabelText("Integration key (routing key)"),
    ).toBeInTheDocument();
  });

  it("renders severity mapping section", () => {
    renderWithProviders(<PagerDutySetup />);

    expect(screen.getByText("Severity mapping")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Map DR events to PagerDuty severity levels.",
      ),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("RPO Violation")).toBeInTheDocument();
    expect(screen.getByLabelText("Recovery Failed")).toBeInTheDocument();
    expect(screen.getByLabelText("Drift Detected")).toBeInTheDocument();
    expect(screen.getByLabelText("Agent Offline")).toBeInTheDocument();
  });

  it("renders Test and Save buttons", () => {
    renderWithProviders(<PagerDutySetup />);

    expect(screen.getByText("Test")).toBeInTheDocument();
    expect(screen.getByText("Save")).toBeInTheDocument();
  });

  it("disables buttons when form is invalid (empty fields)", () => {
    renderWithProviders(<PagerDutySetup />);

    const testButton = screen.getByText("Test").closest("button");
    const saveButton = screen.getByText("Save").closest("button");

    expect(testButton).toBeDisabled();
    expect(saveButton).toBeDisabled();
  });

  it("populates existing config values when provided", () => {
    const existingConfig = {
      id: "pd-config-1",
      service_name: "DR Orchestrator",
      integration_key: "abc123key",
      severity_mapping: {
        rpo_violation: "critical",
        recovery_failed: "critical",
        drift_detected: "warning",
        agent_offline: "error",
      },
    };

    renderWithProviders(
      <PagerDutySetup existingConfig={existingConfig} />,
    );

    expect(
      screen.getByDisplayValue("DR Orchestrator"),
    ).toBeInTheDocument();
  });
});
