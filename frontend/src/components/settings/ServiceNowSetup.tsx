import { useState } from "react";
import {
  Button,
  Form,
  TextInput,
  Stack,
  InlineNotification,
  InlineLoading,
} from "@carbon/react";
import apiClient from "../../api/client";

interface ServiceNowConfig {
  id?: string;
  instance_url: string;
  username: string;
  password: string;
  category: string;
}

interface ServiceNowSetupProps {
  existingConfig?: ServiceNowConfig;
  onSaveComplete?: () => void;
}

export function ServiceNowSetup({
  existingConfig,
  onSaveComplete,
}: ServiceNowSetupProps) {
  const [instanceUrl, setInstanceUrl] = useState(
    existingConfig?.instance_url ?? "",
  );
  const [username, setUsername] = useState(existingConfig?.username ?? "");
  const [password, setPassword] = useState(existingConfig?.password ?? "");
  const [category, setCategory] = useState(
    existingConfig?.category ?? "Software",
  );
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const isValid =
    instanceUrl.trim().length > 0 &&
    username.trim().length > 0 &&
    password.trim().length > 0;

  const handleTest = async () => {
    setTesting(true);
    setError(null);
    setSuccess(null);

    try {
      await apiClient.post("/integrations/test", {
        type: "servicenow",
        config: {
          instance_url: instanceUrl,
          username,
          password,
          category,
        },
      });
      setSuccess("Connection to ServiceNow verified successfully.");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to connect to ServiceNow instance",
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
        type: "servicenow" as const,
        name: `ServiceNow — ${instanceUrl}`,
        config: {
          instance_url: instanceUrl,
          username,
          password,
          category,
        },
      };

      if (existingConfig?.id) {
        await apiClient.put(`/integrations/${existingConfig.id}`, payload);
      } else {
        await apiClient.post("/integrations", payload);
      }

      setSuccess("ServiceNow integration saved successfully.");
      onSaveComplete?.();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Failed to save ServiceNow integration",
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Form onSubmit={handleSave}>
      <Stack gap={6}>
        <h4>ServiceNow Integration</h4>
        <p style={{ color: "var(--cds-text-secondary)" }}>
          Connect ServiceNow to automatically create incidents and change
          requests for DR events and planned operations.
        </p>

        <TextInput
          id="snow-instance-url"
          labelText="Instance URL"
          placeholder="https://your-instance.service-now.com"
          helperText="The base URL of your ServiceNow instance"
          value={instanceUrl}
          onChange={(e) => setInstanceUrl(e.target.value)}
        />

        <TextInput
          id="snow-username"
          labelText="Username"
          placeholder="Enter your ServiceNow username"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />

        <TextInput
          id="snow-password"
          labelText="Password"
          placeholder="Enter your ServiceNow password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          type="password"
        />

        <TextInput
          id="snow-category"
          labelText="Default category"
          placeholder="e.g., Software"
          helperText="Default incident category for DR events"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
        />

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
            {testing ? "Testing..." : "Test Connection"}
          </Button>
          <Button type="submit" disabled={!isValid || saving || testing}>
            {saving ? "Saving..." : "Save"}
          </Button>
          {testing && <InlineLoading description="Connecting to ServiceNow..." />}
        </div>
      </Stack>
    </Form>
  );
}
