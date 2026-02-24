import { useState } from "react";
import {
  Button,
  Form,
  TextInput,
  Select,
  SelectItem,
  Stack,
  InlineNotification,
  InlineLoading,
} from "@carbon/react";
import apiClient from "../../api/client";

interface SeverityMapping {
  rpo_violation: string;
  recovery_failed: string;
  drift_detected: string;
  agent_offline: string;
}

interface PagerDutyConfig {
  id?: string;
  service_name: string;
  integration_key: string;
  severity_mapping: SeverityMapping;
}

interface PagerDutySetupProps {
  existingConfig?: PagerDutyConfig;
  onSaveComplete?: () => void;
}

const SEVERITY_OPTIONS = [
  { value: "critical", label: "Critical" },
  { value: "error", label: "Error" },
  { value: "warning", label: "Warning" },
  { value: "info", label: "Info" },
];

const DEFAULT_SEVERITY_MAPPING: SeverityMapping = {
  rpo_violation: "critical",
  recovery_failed: "critical",
  drift_detected: "warning",
  agent_offline: "error",
};

const SEVERITY_LABELS: Record<keyof SeverityMapping, string> = {
  rpo_violation: "RPO Violation",
  recovery_failed: "Recovery Failed",
  drift_detected: "Drift Detected",
  agent_offline: "Agent Offline",
};

export function PagerDutySetup({ existingConfig, onSaveComplete }: PagerDutySetupProps) {
  const [serviceName, setServiceName] = useState(existingConfig?.service_name ?? "");
  const [integrationKey, setIntegrationKey] = useState(existingConfig?.integration_key ?? "");
  const [severityMapping, setSeverityMapping] = useState<SeverityMapping>(
    existingConfig?.severity_mapping ?? DEFAULT_SEVERITY_MAPPING
  );
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const isValid = serviceName.trim().length > 0 && integrationKey.trim().length > 0;

  const handleSeverityChange = (event: string, value: string) => {
    setSeverityMapping((prev) => ({ ...prev, [event]: value }));
  };

  const handleTest = async () => {
    setTesting(true);
    setError(null);
    setSuccess(null);

    try {
      await apiClient.post("/integrations/test", {
        type: "pagerduty",
        config: {
          service_name: serviceName,
          integration_key: integrationKey,
          severity_mapping: severityMapping,
        },
      });
      setSuccess("Test event sent to PagerDuty successfully.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to send test event to PagerDuty"
      );
    } finally {
      setTesting(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);

    try {
      const payload = {
        type: "pagerduty" as const,
        name: serviceName,
        config: {
          service_name: serviceName,
          integration_key: integrationKey,
          severity_mapping: severityMapping,
        },
      };

      if (existingConfig?.id) {
        await apiClient.put(`/integrations/${existingConfig.id}`, payload);
      } else {
        await apiClient.post("/integrations", payload);
      }

      setSuccess("PagerDuty integration saved successfully.");
      onSaveComplete?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save PagerDuty integration"
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Form onSubmit={handleSave}>
      <Stack gap={6}>
        <h4>PagerDuty Integration</h4>
        <p style={{ color: "var(--cds-text-secondary)" }}>
          Connect PagerDuty to receive incident alerts for DR events.
        </p>

        <TextInput
          id="pd-service-name"
          labelText="Service name"
          placeholder="e.g., DR Orchestrator"
          value={serviceName}
          onChange={(e) => setServiceName(e.target.value)}
        />

        <TextInput
          id="pd-integration-key"
          labelText="Integration key (routing key)"
          placeholder="Enter your PagerDuty integration key"
          value={integrationKey}
          onChange={(e) => setIntegrationKey(e.target.value)}
          type="password"
        />

        <div>
          <p style={{ fontWeight: 600, marginBottom: "0.5rem" }}>Severity mapping</p>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem", marginBottom: "1rem" }}>
            Map DR events to PagerDuty severity levels.
          </p>
          <Stack gap={4}>
            {(Object.keys(SEVERITY_LABELS) as (keyof SeverityMapping)[]).map((eventKey) => (
              <Select
                key={eventKey}
                id={`pd-severity-${eventKey}`}
                labelText={SEVERITY_LABELS[eventKey]}
                value={severityMapping[eventKey]}
                onChange={(e) => handleSeverityChange(eventKey, e.target.value)}
              >
                {SEVERITY_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value} text={opt.label} />
                ))}
              </Select>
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

        <div style={{ display: "flex", gap: "1rem", alignItems: "center" }}>
          <Button
            kind="secondary"
            onClick={handleTest}
            disabled={!isValid || testing || saving}
          >
            {testing ? "Testing..." : "Test"}
          </Button>
          <Button
            type="submit"
            disabled={!isValid || saving || testing}
          >
            {saving ? "Saving..." : "Save"}
          </Button>
          {testing && <InlineLoading description="Sending test event..." />}
        </div>
      </Stack>
    </Form>
  );
}
