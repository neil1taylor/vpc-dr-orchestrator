import { useState } from "react";
import {
  Button,
  Form,
  NumberInput,
  Select,
  SelectItem,
  Stack,
  InlineNotification,
} from "@carbon/react";
import apiClient from "../../api/client";

interface BRSSetupProps {
  applicationId: string;
  applicationName: string;
  onSetupComplete?: () => void;
}

const SCHEDULE_OPTIONS = [
  { value: "0 */4 * * *", label: "Every 4 hours" },
  { value: "0 */8 * * *", label: "Every 8 hours" },
  { value: "0 0 * * *", label: "Daily" },
  { value: "0 0 * * 0", label: "Weekly" },
];

export function BRSSetup({
  applicationId,
  applicationName,
  onSetupComplete,
}: BRSSetupProps) {
  const [schedule, setSchedule] = useState(SCHEDULE_OPTIONS[0].value);
  const [retentionDays, setRetentionDays] = useState(30);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);

    try {
      await apiClient.post(`/brs/${applicationId}/setup`, {
        schedule,
        retention_days: retentionDays,
      });
      setSuccess(true);
      onSetupComplete?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to enable BRS protection"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Form onSubmit={handleSubmit}>
      <Stack gap={6}>
        <h4>Enable BRS Protection for {applicationName}</h4>
        <p>
          Configure IBM Cloud Backup and Recovery Service to protect this
          application with granular backup and restore capabilities.
        </p>

        <Select
          id="brs-schedule"
          labelText="Backup schedule"
          value={schedule}
          onChange={(e) => setSchedule(e.target.value)}
        >
          {SCHEDULE_OPTIONS.map((opt) => (
            <SelectItem key={opt.value} value={opt.value} text={opt.label} />
          ))}
        </Select>

        <NumberInput
          id="brs-retention"
          label="Retention (days)"
          min={1}
          max={365}
          value={retentionDays}
          onChange={(_e, { value }) => setRetentionDays(Number(value))}
        />

        {error && (
          <InlineNotification
            kind="error"
            title="Error"
            subtitle={error}
            lowContrast
          />
        )}

        {success && (
          <InlineNotification
            kind="success"
            title="BRS enabled"
            subtitle={`Backup and Recovery Service has been configured for ${applicationName}.`}
            lowContrast
          />
        )}

        <Button type="submit" disabled={submitting || success}>
          {submitting ? "Enabling..." : "Enable BRS Protection"}
        </Button>
      </Stack>
    </Form>
  );
}
