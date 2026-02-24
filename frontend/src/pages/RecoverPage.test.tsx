import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../hooks/useApplications", () => ({
  useApplications: vi.fn(),
}));

vi.mock("../hooks/useRecovery", () => ({
  useInitiateRecovery: vi.fn(),
  useRecoveryEvents: vi.fn(),
  useRecoveryStatus: vi.fn(),
  useConfirmStep: vi.fn(),
  useCancelRecovery: vi.fn(),
}));

vi.mock("../components/recovery/RecoveryProgress", () => ({
  RecoveryProgress: () => <div data-testid="recovery-progress" />,
}));

import { useApplications } from "../hooks/useApplications";
import {
  useInitiateRecovery,
  useRecoveryEvents,
  useRecoveryStatus,
  useConfirmStep,
  useCancelRecovery,
} from "../hooks/useRecovery";

const mockUseApplications = useApplications as ReturnType<typeof vi.fn>;
const mockUseInitiateRecovery = useInitiateRecovery as ReturnType<typeof vi.fn>;
const mockUseRecoveryEvents = useRecoveryEvents as ReturnType<typeof vi.fn>;
const mockUseRecoveryStatus = useRecoveryStatus as ReturnType<typeof vi.fn>;
const mockUseConfirmStep = useConfirmStep as ReturnType<typeof vi.fn>;
const mockUseCancelRecovery = useCancelRecovery as ReturnType<typeof vi.fn>;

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

import RecoverPage from "./RecoverPage";

describe("RecoverPage", () => {
  beforeEach(() => {
    mockUseApplications.mockReturnValue({
      data: {
        items: [
          {
            id: "app-1",
            name: "Web App",
            tier: "business",
            status: "protected",
            source_region: "us-south",
            target_region: "us-east",
          },
        ],
        total: 1,
      },
    });
    mockUseInitiateRecovery.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
      isError: false,
    });
    mockUseRecoveryEvents.mockReturnValue({
      data: { items: [], total: 0 },
      isLoading: false,
    });
    mockUseRecoveryStatus.mockReturnValue({ data: null });
    mockUseConfirmStep.mockReturnValue({ mutate: vi.fn(), isPending: false });
    mockUseCancelRecovery.mockReturnValue({ mutate: vi.fn(), isPending: false });
  });

  it("renders page heading", () => {
    renderWithProviders(<RecoverPage />);

    expect(screen.getByText("Recovery")).toBeInTheDocument();
    expect(
      screen.getByText("Failover and failback operations"),
    ).toBeInTheDocument();
  });

  it("renders Active Recovery and History tabs", () => {
    renderWithProviders(<RecoverPage />);

    expect(screen.getByText("Active Recovery")).toBeInTheDocument();
    expect(screen.getByText("History")).toBeInTheDocument();
  });

  it("renders application select on Active Recovery tab", () => {
    renderWithProviders(<RecoverPage />);

    expect(screen.getByLabelText("Application")).toBeInTheDocument();
  });

  it("renders Initiate Recovery button", () => {
    renderWithProviders(<RecoverPage />);

    expect(
      screen.getByText("Initiate Recovery"),
    ).toBeInTheDocument();
  });

  it("disables Initiate Recovery when no app selected", () => {
    renderWithProviders(<RecoverPage />);

    const button = screen.getByText("Initiate Recovery").closest("button");
    expect(button).toBeDisabled();
  });
});
