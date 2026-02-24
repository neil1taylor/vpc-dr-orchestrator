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

interface SlackConfig {
  id?: string;
  workspace_name: string;
  webhook_url: string;
  default_channel: string;
}

interface SlackSetupProps {
  existingConfig?: SlackConfig;
  onSaveComplete?: () => void;
}

export function SlackSetup({ existingConfig, onSaveComplete }: SlackSetupProps) {
  const [workspaceName, setWorkspaceName] = useState(existingConfig?.workspace_name ?? "");
  const [webhookUrl, setWebhookUrl] = useState(existingConfig?.webhook_url ?? "");
  const [defaultChannel, setDefaultChannel] = useState(existingConfig?.default_channel ?? "");
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const isValid = workspaceName.trim().length > 0
    && webhookUrl.trim().length > 0
    && defaultChannel.trim().length > 0;

  const handleTestConnection = async () => {
    setTesting(true);
    setError(null);
    setSuccess(null);

    try {
      await apiClient.post("/integrations/test", {
        type: "slack",
        config: {
          workspace_name: workspaceName,
          webhook_url: webhookUrl,
          default_channel: defaultChannel,
        },
      });
      setSuccess("Test message sent successfully to Slack.");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to send test message to Slack"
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
        type: "slack" as const,
        name: workspaceName,
        config: {
          workspace_name: workspaceName,
          webhook_url: webhookUrl,
          default_channel: defaultChannel,
        },
      };

      if (existingConfig?.id) {
        await apiClient.put(`/integrations/${existingConfig.id}`, payload);
      } else {
        await apiClient.post("/integrations", payload);
      }

      setSuccess("Slack integration saved successfully.");
      onSaveComplete?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save Slack integration"
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <Form onSubmit={handleSave}>
      <Stack gap={6}>
        <h4>Slack Integration</h4>
        <p style={{ color: "var(--cds-text-secondary)" }}>
          Configure a Slack webhook to receive DR notifications in your workspace.
        </p>

        <TextInput
          id="slack-workspace"
          labelText="Workspace name"
          placeholder="e.g., My Company"
          value={workspaceName}
          onChange={(e) => setWorkspaceName(e.target.value)}
        />

        <TextInput
          id="slack-webhook-url"
          labelText="Webhook URL"
          placeholder="https://hooks.slack.com/services/..."
          value={webhookUrl}
          onChange={(e) => setWebhookUrl(e.target.value)}
          type="url"
        />

        <TextInput
          id="slack-channel"
          labelText="Default channel"
          placeholder="e.g., #dr-alerts"
          value={defaultChannel}
          onChange={(e) => setDefaultChannel(e.target.value)}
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
            onClick={handleTestConnection}
            disabled={!isValid || testing || saving}
          >
            {testing ? "Testing..." : "Test Connection"}
          </Button>
          <Button
            type="submit"
            disabled={!isValid || saving || testing}
          >
            {saving ? "Saving..." : "Save"}
          </Button>
          {testing && <InlineLoading description="Sending test message..." />}
        </div>
      </Stack>
    </Form>
  );
}
