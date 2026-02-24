import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import type { ReactNode } from "react";

vi.mock("../../api/client", () => ({
  default: {
    get: vi.fn(),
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

import { ReportTemplateEditor } from "./ReportTemplateEditor";

describe("ReportTemplateEditor", () => {
  it("renders new template heading when no templateId", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(
      screen.getByText("New Report Template"),
    ).toBeInTheDocument();
  });

  it("renders template name input", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByLabelText("Template name")).toBeInTheDocument();
  });

  it("renders company name input", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByLabelText("Company name")).toBeInTheDocument();
  });

  it("renders logo URL input", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByLabelText("Logo URL")).toBeInTheDocument();
  });

  it("renders color inputs", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByLabelText("Primary color")).toBeInTheDocument();
    expect(screen.getByLabelText("Secondary color")).toBeInTheDocument();
  });

  it("renders header and footer text areas", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByLabelText("Header text")).toBeInTheDocument();
    expect(screen.getByLabelText("Footer text")).toBeInTheDocument();
  });

  it("renders report sections toggles", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByText("Report sections")).toBeInTheDocument();
    expect(
      screen.getByText(
        "Toggle which sections to include in the generated report.",
      ),
    ).toBeInTheDocument();
  });

  it("renders preview pane", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByText("Preview")).toBeInTheDocument();
    expect(screen.getByText("Company Name")).toBeInTheDocument();
  });

  it("renders Save Template button", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    expect(screen.getByText("Save Template")).toBeInTheDocument();
  });

  it("disables save button when name is empty", () => {
    renderWithProviders(
      <ReportTemplateEditor onSave={vi.fn()} />,
    );

    const saveButton = screen.getByText("Save Template").closest("button");
    expect(saveButton).toBeDisabled();
  });
});
