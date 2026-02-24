import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../hooks/useApplications", () => ({
  useCreateApplication: vi.fn(),
}));

vi.mock("../../hooks/useSettings", () => ({
  useAccounts: vi.fn(),
  useRegions: vi.fn(),
}));

vi.mock("../../hooks/useDiscovery", () => ({
  useStartScan: vi.fn(),
  useScanStatus: vi.fn(),
}));

import { useCreateApplication } from "../../hooks/useApplications";
import { useAccounts, useRegions } from "../../hooks/useSettings";
import { useStartScan, useScanStatus } from "../../hooks/useDiscovery";

const mockUseCreateApplication = useCreateApplication as ReturnType<
  typeof vi.fn
>;
const mockUseAccounts = useAccounts as ReturnType<typeof vi.fn>;
const mockUseRegions = useRegions as ReturnType<typeof vi.fn>;
const mockUseStartScan = useStartScan as ReturnType<typeof vi.fn>;
const mockUseScanStatus = useScanStatus as ReturnType<typeof vi.fn>;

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

import { OnboardingWizard } from "./OnboardingWizard";

describe("OnboardingWizard", () => {
  const defaultProps = {
    onComplete: vi.fn(),
    onCancel: vi.fn(),
  };

  beforeEach(() => {
    vi.clearAllMocks();
    mockUseCreateApplication.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    mockUseAccounts.mockReturnValue({ data: [] });
    mockUseRegions.mockReturnValue({ data: null });
    mockUseStartScan.mockReturnValue({
      mutate: vi.fn(),
      isPending: false,
    });
    mockUseScanStatus.mockReturnValue({ data: null });
  });

  it("renders first step with application name input", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    expect(
      screen.getByText("Name your application"),
    ).toBeInTheDocument();
    expect(screen.getByLabelText("Application name")).toBeInTheDocument();
    expect(
      screen.getByLabelText("Description (optional)"),
    ).toBeInTheDocument();
  });

  it("shows progress steps", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    expect(screen.getByText("Name")).toBeInTheDocument();
    expect(screen.getByText("Impact")).toBeInTheDocument();
    expect(screen.getByText("Discover")).toBeInTheDocument();
    expect(screen.getByText("Review")).toBeInTheDocument();
    expect(screen.getByText("Target")).toBeInTheDocument();
    expect(screen.getByText("Confirm")).toBeInTheDocument();
  });

  it("shows Cancel and Next buttons on first step", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    expect(screen.getByText("Cancel")).toBeInTheDocument();
    expect(screen.getByText("Next")).toBeInTheDocument();
  });

  it("disables Next button when name is empty", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    const nextButton = screen.getByText("Next").closest("button");
    expect(nextButton).toBeDisabled();
  });

  it("enables Next button when name is filled in", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    const nameInput = screen.getByLabelText("Application name");
    fireEvent.change(nameInput, { target: { value: "My Web App" } });

    const nextButton = screen.getByText("Next").closest("button");
    expect(nextButton).not.toBeDisabled();
  });

  it("calls onCancel when Cancel is clicked on first step", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    fireEvent.click(screen.getByText("Cancel"));

    expect(defaultProps.onCancel).toHaveBeenCalled();
  });

  it("shows helper text on first step", () => {
    renderWithProviders(<OnboardingWizard {...defaultProps} />);

    expect(
      screen.getByText(
        "Give your application a name that your team will recognize.",
      ),
    ).toBeInTheDocument();
  });
});
