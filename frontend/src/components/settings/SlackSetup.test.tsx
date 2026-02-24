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

import { SlackSetup } from "./SlackSetup";

describe("SlackSetup", () => {
  it("renders form heading and description", () => {
    renderWithProviders(<SlackSetup />);

    expect(screen.getByText("Slack Integration")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Configure a Slack webhook to receive DR notifications in your workspace.",
      ),
    ).toBeInTheDocument();
  });

  it("renders workspace name input", () => {
    renderWithProviders(<SlackSetup />);

    expect(screen.getByLabelText("Workspace name")).toBeInTheDocument();
  });

  it("renders webhook URL input", () => {
    renderWithProviders(<SlackSetup />);

    expect(screen.getByLabelText("Webhook URL")).toBeInTheDocument();
  });

  it("renders default channel input", () => {
    renderWithProviders(<SlackSetup />);

    expect(screen.getByLabelText("Default channel")).toBeInTheDocument();
  });

  it("renders Test Connection and Save buttons", () => {
    renderWithProviders(<SlackSetup />);

    expect(screen.getByText("Test Connection")).toBeInTheDocument();
    expect(screen.getByText("Save")).toBeInTheDocument();
  });

  it("populates existing config values when provided", () => {
    const existingConfig = {
      id: "config-1",
      workspace_name: "Acme Inc",
      webhook_url: "https://hooks.slack.com/services/T00/B00/xxxx",
      default_channel: "#dr-alerts",
    };

    renderWithProviders(<SlackSetup existingConfig={existingConfig} />);

    expect(screen.getByDisplayValue("Acme Inc")).toBeInTheDocument();
    expect(
      screen.getByDisplayValue(
        "https://hooks.slack.com/services/T00/B00/xxxx",
      ),
    ).toBeInTheDocument();
    expect(screen.getByDisplayValue("#dr-alerts")).toBeInTheDocument();
  });

  it("disables buttons when form is invalid (empty fields)", () => {
    renderWithProviders(<SlackSetup />);

    const testButton = screen.getByText("Test Connection").closest("button");
    const saveButton = screen.getByText("Save").closest("button");

    expect(testButton).toBeDisabled();
    expect(saveButton).toBeDisabled();
  });
});
