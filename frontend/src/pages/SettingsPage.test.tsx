import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useSettings", () => ({
  useAccounts: vi.fn(),
  useConnectAccount: vi.fn(),
}));

vi.mock("../api/client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
  },
}));

vi.mock("../components/settings/SlackSetup", () => ({
  SlackSetup: () => <div data-testid="slack-setup">Slack Setup</div>,
}));

vi.mock("../components/settings/PagerDutySetup", () => ({
  PagerDutySetup: () => <div data-testid="pagerduty-setup">PagerDuty Setup</div>,
}));

vi.mock("../components/settings/NotificationRules", () => ({
  NotificationRules: () => <div data-testid="notification-rules">Notification Rules</div>,
}));

vi.mock("../components/settings/APIKeyManagement", () => ({
  APIKeyManagement: () => <div data-testid="api-key-management">API Keys</div>,
}));

import { useAccounts, useConnectAccount } from "../hooks/useSettings";

const mockUseAccounts = useAccounts as ReturnType<typeof vi.fn>;
const mockUseConnectAccount = useConnectAccount as ReturnType<typeof vi.fn>;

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

import SettingsPage from "./SettingsPage";

describe("SettingsPage", () => {
  beforeEach(() => {
    mockUseConnectAccount.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
      error: null,
    });
  });

  it("renders Settings heading", () => {
    mockUseAccounts.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<SettingsPage />);

    expect(screen.getByText("Settings")).toBeInTheDocument();
    expect(
      screen.getByText("Account connections, notifications, and team"),
    ).toBeInTheDocument();
  });

  it("shows loading state for accounts", () => {
    mockUseAccounts.mockReturnValue({ data: null, isLoading: true });

    renderWithProviders(<SettingsPage />);

    expect(screen.getByText("Loading accounts...")).toBeInTheDocument();
  });

  it("shows no accounts message when empty", () => {
    mockUseAccounts.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<SettingsPage />);

    expect(
      screen.getByText(
        /No accounts connected yet/,
      ),
    ).toBeInTheDocument();
  });

  it("renders connected accounts when available", () => {
    mockUseAccounts.mockReturnValue({
      data: [
        {
          id: "acct-1",
          name: "Production",
          ibm_cloud_account_id: "abc123",
          status: "active",
        },
      ],
      isLoading: false,
    });

    renderWithProviders(<SettingsPage />);

    expect(screen.getByText("Connected Accounts")).toBeInTheDocument();
    expect(screen.getByText("Production")).toBeInTheDocument();
    expect(screen.getByText("abc123")).toBeInTheDocument();
  });

  it("renders integration tabs", () => {
    mockUseAccounts.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<SettingsPage />);

    expect(screen.getByText("Integrations")).toBeInTheDocument();
    expect(screen.getByText("Slack")).toBeInTheDocument();
    expect(screen.getByText("PagerDuty")).toBeInTheDocument();
    expect(screen.getAllByText("Notification Rules").length).toBeGreaterThan(0);
    expect(screen.getAllByText("API Keys").length).toBeGreaterThan(0);
  });

  it("renders Connect Account button", () => {
    mockUseAccounts.mockReturnValue({ data: [], isLoading: false });

    renderWithProviders(<SettingsPage />);

    expect(screen.getByText("Connect Account")).toBeInTheDocument();
  });
});
