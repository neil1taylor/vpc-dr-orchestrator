import { useState, useEffect, useCallback } from "react";
import {
  Button,
  Tile,
  Tag,
  ProgressIndicator,
  ProgressStep,
  InlineLoading,
  InlineNotification,
  Stack,
} from "@carbon/react";
import apiClient from "../../api/client";

interface StandbyResource {
  id: string;
  resource_name: string;
  resource_type: string;
  source_crn: string;
  standby_crn: string | null;
  status: "pending" | "provisioning" | "provisioned" | "synced" | "error";
  last_synced_at: string | null;
  error_message: string | null;
}

interface StandbyStatus {
  application_id: string;
  overall_status: "not_provisioned" | "provisioning" | "provisioned" | "synced" | "error";
  current_step: number;
  resources: StandbyResource[];
}

interface CriticalTierSetupProps {
  applicationId: string;
  tier: string;
}

const PROVISIONING_STEPS = [
  "Validate source resources",
  "Create target VPC networking",
  "Provision standby compute",
  "Configure storage replication",
  "Verify standby readiness",
];

const resourceStatusTag = (
  status: StandbyResource["status"],
): { type: "green" | "blue" | "gray" | "red" | "purple"; label: string } => {
  switch (status) {
    case "synced":
      return { type: "green", label: "Synced" };
    case "provisioned":
      return { type: "blue", label: "Provisioned" };
    case "provisioning":
      return { type: "purple", label: "Provisioning" };
    case "error":
      return { type: "red", label: "Error" };
    default:
      return { type: "gray", label: "Pending" };
  }
};

export function CriticalTierSetup({ applicationId, tier }: CriticalTierSetupProps) {
  const [standbyStatus, setStandbyStatus] = useState<StandbyStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [provisioning, setProvisioning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pollingEnabled, setPollingEnabled] = useState(false);

  const tierLabel = tier === "always_on" ? "Always On" : "Critical";

  const fetchStatus = useCallback(async () => {
    try {
      const response = await apiClient.get<StandbyStatus>(`/applications/${applicationId}/standby`);
      setStandbyStatus(response.data);

      // Stop polling once provisioning is complete or has errored
      const status = response.data.overall_status;
      if (status === "provisioned" || status === "synced" || status === "error") {
        setPollingEnabled(false);
      }
    } catch (err) {
      // 404 means no standby is configured yet — that is fine
      if ((err as { response?: { status: number } }).response?.status === 404) {
        setStandbyStatus(null);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load standby status");
      }
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  useEffect(() => {
    if (!pollingEnabled) return;
    const interval = setInterval(fetchStatus, 5000);
    return () => clearInterval(interval);
  }, [pollingEnabled, fetchStatus]);

  const handleProvision = async () => {
    setProvisioning(true);
    setError(null);

    try {
      await apiClient.post(`/applications/${applicationId}/standby/provision`);
      setPollingEnabled(true);
      await fetchStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start standby provisioning");
    } finally {
      setProvisioning(false);
    }
  };

  if (loading) {
    return <InlineLoading description="Loading standby status..." />;
  }

  const isProvisioned =
    standbyStatus?.overall_status === "provisioned" || standbyStatus?.overall_status === "synced";
  const isProvisioningInProgress =
    standbyStatus?.overall_status === "provisioning" || pollingEnabled;
  const currentStep = standbyStatus?.current_step ?? 0;
  const resources = standbyStatus?.resources ?? [];

  return (
    <div>
      <Stack gap={6}>
        <div>
          <h4>{tierLabel} Tier Setup</h4>
          <p style={{ color: "var(--cds-text-secondary)", marginTop: "0.25rem" }}>
            {tier === "always_on"
              ? "Provision and maintain a fully running standby environment for near-zero RPO."
              : "Provision a full standby infrastructure (stopped) for rapid failover."}
          </p>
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

        {/* Provisioning Progress */}
        {(isProvisioningInProgress || isProvisioned) && (
          <div>
            <p style={{ fontWeight: 600, marginBottom: "0.75rem" }}>Provisioning Progress</p>
            <ProgressIndicator currentIndex={currentStep} spaceEqually>
              {PROVISIONING_STEPS.map((label, idx) => (
                <ProgressStep
                  key={idx}
                  label={label}
                  complete={idx < currentStep}
                  current={idx === currentStep && isProvisioningInProgress}
                />
              ))}
            </ProgressIndicator>
            {isProvisioningInProgress && (
              <div style={{ marginTop: "1rem" }}>
                <InlineLoading description={`${PROVISIONING_STEPS[currentStep]}...`} />
              </div>
            )}
          </div>
        )}

        {/* Standby Resources */}
        {resources.length > 0 && (
          <div>
            <p style={{ fontWeight: 600, marginBottom: "0.75rem" }}>Standby Resources</p>
            {resources.map((resource) => {
              const tagInfo = resourceStatusTag(resource.status);
              return (
                <Tile key={resource.id} style={{ marginBottom: "0.5rem" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <div>
                      <p style={{ fontWeight: 600 }}>{resource.resource_name}</p>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        {resource.resource_type}
                        {resource.standby_crn && (
                          <span style={{ marginLeft: "0.5rem" }}>
                            Standby: {resource.standby_crn}
                          </span>
                        )}
                      </p>
                    </div>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                      {resource.status === "provisioning" && <InlineLoading description="" />}
                      <Tag type={tagInfo.type} size="sm">
                        {tagInfo.label}
                      </Tag>
                    </div>
                  </div>
                  {resource.last_synced_at && (
                    <p
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--cds-text-helper)",
                        marginTop: "0.25rem",
                      }}
                    >
                      Last synced: {new Date(resource.last_synced_at).toLocaleString()}
                    </p>
                  )}
                  {resource.error_message && (
                    <p
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--cds-support-error)",
                        marginTop: "0.25rem",
                      }}
                    >
                      {resource.error_message}
                    </p>
                  )}
                </Tile>
              );
            })}
          </div>
        )}

        {/* No standby provisioned yet */}
        {!standbyStatus && (
          <Tile>
            <div style={{ textAlign: "center", padding: "2rem" }}>
              <p style={{ fontWeight: 600, marginBottom: "0.5rem" }}>
                No standby environment configured
              </p>
              <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
                Provision a standby environment to enable {tierLabel} tier protection. This will
                create matching infrastructure in the target region.
              </p>
            </div>
          </Tile>
        )}

        {/* Provision button */}
        {!isProvisioned && !isProvisioningInProgress && (
          <div>
            <Button onClick={handleProvision} disabled={provisioning}>
              {provisioning ? "Starting Provisioning..." : "Provision Standby"}
            </Button>
          </div>
        )}

        {isProvisioned && (
          <InlineNotification
            kind="success"
            title="Standby ready"
            subtitle={`Standby environment is ${standbyStatus?.overall_status === "synced" ? "provisioned and synced" : "provisioned"}.`}
            lowContrast
          />
        )}
      </Stack>
    </div>
  );
}
