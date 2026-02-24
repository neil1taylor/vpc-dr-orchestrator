import { useState, useEffect } from "react";
import {
  Button,
  Form,
  TextInput,
  TextArea,
  Toggle,
  Stack,
  Tile,
  InlineNotification,
  InlineLoading,
} from "@carbon/react";
import apiClient from "../../api/client";

interface ReportTemplate {
  id?: string;
  name: string;
  company_name: string;
  logo_url: string;
  primary_color: string;
  secondary_color: string;
  header_text: string;
  footer_text: string;
  sections: string[];
  is_default: boolean;
}

interface ReportTemplateEditorProps {
  templateId?: string;
  onSave: () => void;
}

const AVAILABLE_SECTIONS = [
  { key: "executive_summary", label: "Executive Summary" },
  { key: "compliance_summary", label: "Compliance Summary" },
  { key: "application_readiness", label: "Application Readiness" },
  { key: "cost_summary", label: "Cost Analysis" },
  { key: "recent_recovery_events", label: "Recent Recovery Events" },
  { key: "overall_readiness_score", label: "Readiness Score" },
  { key: "predictions", label: "Predictive Analytics" },
];

const DEFAULT_TEMPLATE: ReportTemplate = {
  name: "",
  company_name: "",
  logo_url: "",
  primary_color: "#0f62fe",
  secondary_color: "#393939",
  header_text: "",
  footer_text: "",
  sections: AVAILABLE_SECTIONS.map((s) => s.key),
  is_default: false,
};

export function ReportTemplateEditor({
  templateId,
  onSave,
}: ReportTemplateEditorProps) {
  const [template, setTemplate] = useState<ReportTemplate>(DEFAULT_TEMPLATE);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (templateId) {
      setLoading(true);
      apiClient
        .get(`/reports/templates/${templateId}`)
        .then((res) => {
          const data = res.data;
          setTemplate({
            id: data.id,
            name: data.name ?? "",
            company_name: data.company_name ?? "",
            logo_url: data.logo_url ?? "",
            primary_color: data.primary_color ?? "#0f62fe",
            secondary_color: data.secondary_color ?? "#393939",
            header_text: data.header_text ?? "",
            footer_text: data.footer_text ?? "",
            sections: data.sections ?? AVAILABLE_SECTIONS.map((s) => s.key),
            is_default: data.is_default ?? false,
          });
        })
        .catch(() => {
          setError("Failed to load template");
        })
        .finally(() => setLoading(false));
    }
  }, [templateId]);

  const handleSectionToggle = (sectionKey: string, enabled: boolean) => {
    setTemplate((prev) => ({
      ...prev,
      sections: enabled
        ? [...prev.sections, sectionKey]
        : prev.sections.filter((s) => s !== sectionKey),
    }));
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);

    try {
      const payload = {
        name: template.name,
        company_name: template.company_name || null,
        logo_url: template.logo_url || null,
        primary_color: template.primary_color,
        secondary_color: template.secondary_color,
        header_text: template.header_text || null,
        footer_text: template.footer_text || null,
        sections_json: JSON.stringify(template.sections),
        is_default: template.is_default,
      };

      if (templateId) {
        await apiClient.put(`/reports/templates/${templateId}`, payload);
      } else {
        await apiClient.post("/reports/templates", payload);
      }

      setSuccess("Template saved successfully.");
      onSave();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save report template",
      );
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <InlineLoading description="Loading template..." />;
  }

  const isValid = template.name.trim().length > 0;

  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1.5rem" }}>
      {/* Editor form */}
      <div>
        <Form onSubmit={handleSave}>
          <Stack gap={6}>
            <h4>{templateId ? "Edit Report Template" : "New Report Template"}</h4>

            <TextInput
              id="tpl-name"
              labelText="Template name"
              placeholder="e.g., Monthly Client Report"
              value={template.name}
              onChange={(e) =>
                setTemplate((prev) => ({ ...prev, name: e.target.value }))
              }
              required
            />

            <TextInput
              id="tpl-company-name"
              labelText="Company name"
              placeholder="e.g., Acme Cloud Services"
              helperText="Displayed in report header and footer"
              value={template.company_name}
              onChange={(e) =>
                setTemplate((prev) => ({
                  ...prev,
                  company_name: e.target.value,
                }))
              }
            />

            <TextInput
              id="tpl-logo-url"
              labelText="Logo URL"
              placeholder="https://example.com/logo.png"
              helperText="URL to your company logo (PNG or SVG recommended)"
              value={template.logo_url}
              onChange={(e) =>
                setTemplate((prev) => ({ ...prev, logo_url: e.target.value }))
              }
            />

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
              <TextInput
                id="tpl-primary-color"
                labelText="Primary color"
                placeholder="#0f62fe"
                value={template.primary_color}
                onChange={(e) =>
                  setTemplate((prev) => ({
                    ...prev,
                    primary_color: e.target.value,
                  }))
                }
              />
              <TextInput
                id="tpl-secondary-color"
                labelText="Secondary color"
                placeholder="#393939"
                value={template.secondary_color}
                onChange={(e) =>
                  setTemplate((prev) => ({
                    ...prev,
                    secondary_color: e.target.value,
                  }))
                }
              />
            </div>

            <TextArea
              id="tpl-header-text"
              labelText="Header text"
              placeholder="Custom header text for the report"
              value={template.header_text}
              onChange={(e) =>
                setTemplate((prev) => ({
                  ...prev,
                  header_text: e.target.value,
                }))
              }
              rows={2}
            />

            <TextArea
              id="tpl-footer-text"
              labelText="Footer text"
              placeholder="e.g., Confidential — For internal use only"
              value={template.footer_text}
              onChange={(e) =>
                setTemplate((prev) => ({
                  ...prev,
                  footer_text: e.target.value,
                }))
              }
              rows={2}
            />

            <div>
              <p style={{ fontWeight: 600, marginBottom: "0.5rem" }}>
                Report sections
              </p>
              <p
                style={{
                  color: "var(--cds-text-secondary)",
                  fontSize: "0.875rem",
                  marginBottom: "1rem",
                }}
              >
                Toggle which sections to include in the generated report.
              </p>
              <Stack gap={4}>
                {AVAILABLE_SECTIONS.map((section) => (
                  <Toggle
                    key={section.key}
                    id={`tpl-section-${section.key}`}
                    labelText={section.label}
                    toggled={template.sections.includes(section.key)}
                    onToggle={(checked) =>
                      handleSectionToggle(section.key, checked)
                    }
                    size="sm"
                  />
                ))}
              </Stack>
            </div>

            {error && (
              <InlineNotification
                kind="error"
                title="Error"
                subtitle={error}
                lowContrast
                onCloseButtonClick={() => setError(null)}
              />
            )}

            {success && (
              <InlineNotification
                kind="success"
                title="Success"
                subtitle={success}
                lowContrast
                onCloseButtonClick={() => setSuccess(null)}
              />
            )}

            <div style={{ display: "flex", gap: "1rem" }}>
              <Button type="submit" disabled={!isValid || saving}>
                {saving ? "Saving..." : "Save Template"}
              </Button>
            </div>
          </Stack>
        </Form>
      </div>

      {/* Preview pane */}
      <div>
        <h4 style={{ marginBottom: "1rem" }}>Preview</h4>
        <Tile
          style={{
            border: `2px solid ${template.primary_color || "#0f62fe"}`,
            padding: 0,
            overflow: "hidden",
          }}
        >
          {/* Header */}
          <div
            style={{
              background: template.primary_color || "#0f62fe",
              color: "#fff",
              padding: "1rem 1.5rem",
              display: "flex",
              alignItems: "center",
              gap: "1rem",
            }}
          >
            {template.logo_url && (
              <img
                src={template.logo_url}
                alt="Logo"
                style={{ height: "32px", maxWidth: "120px", objectFit: "contain" }}
                onError={(e) => {
                  (e.target as HTMLImageElement).style.display = "none";
                }}
              />
            )}
            <div>
              <div style={{ fontWeight: 600, fontSize: "1rem" }}>
                {template.company_name || "Company Name"}
              </div>
              {template.header_text && (
                <div style={{ fontSize: "0.75rem", opacity: 0.85, marginTop: "0.25rem" }}>
                  {template.header_text}
                </div>
              )}
            </div>
          </div>

          {/* Body */}
          <div style={{ padding: "1.5rem" }}>
            <h5 style={{ marginBottom: "0.75rem" }}>
              DR Report — {new Date().toISOString().slice(0, 10)}
            </h5>

            {template.sections.length === 0 ? (
              <p style={{ color: "var(--cds-text-secondary)", fontStyle: "italic" }}>
                No sections selected
              </p>
            ) : (
              <Stack gap={3}>
                {AVAILABLE_SECTIONS.filter((s) =>
                  template.sections.includes(s.key),
                ).map((section) => (
                  <div
                    key={section.key}
                    style={{
                      padding: "0.5rem 0.75rem",
                      borderLeft: `3px solid ${template.secondary_color || "#393939"}`,
                      background: "var(--cds-layer-02)",
                      fontSize: "0.875rem",
                    }}
                  >
                    {section.label}
                  </div>
                ))}
              </Stack>
            )}
          </div>

          {/* Footer */}
          {template.footer_text && (
            <div
              style={{
                borderTop: `1px solid ${template.secondary_color || "#393939"}`,
                padding: "0.75rem 1.5rem",
                fontSize: "0.75rem",
                color: "var(--cds-text-secondary)",
              }}
            >
              {template.footer_text}
            </div>
          )}
        </Tile>
      </div>
    </div>
  );
}
