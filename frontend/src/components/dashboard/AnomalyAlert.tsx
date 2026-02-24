import { Tile, Tag, Button, InlineLoading } from "@carbon/react";
import {
  WarningAlt,
  ErrorFilled,
  InformationFilled,
  Checkmark,
} from "@carbon/icons-react";
import { useAnomalies, useResolveAnomaly } from "../../hooks/useDashboard";
import type { AnomalyRecord } from "../../types";

const SEVERITY_CONFIG: Record<
  string,
  {
    icon: typeof WarningAlt;
    tagType: "red" | "gray" | "blue";
    label: string;
  }
> = {
  critical: { icon: ErrorFilled, tagType: "red", label: "Critical" },
  warning: { icon: WarningAlt, tagType: "gray", label: "Warning" },
  info: { icon: InformationFilled, tagType: "blue", label: "Info" },
};

const ANOMALY_TYPE_LABELS: Record<string, string> = {
  snapshot_size_spike: "Snapshot Size Spike",
  change_rate_spike: "Change Rate Spike",
  entropy_change: "Entropy Change",
  missed_snapshot: "Missed Snapshot",
  snapshot_failures: "Snapshot Failures",
};

function formatTimestamp(ts: string | null): string {
  if (!ts) return "Unknown";
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

interface AnomalyAlertProps {
  applicationId?: string;
}

export function AnomalyAlert({ applicationId }: AnomalyAlertProps) {
  const { data, isLoading } = useAnomalies(applicationId, false);
  const resolveMutation = useResolveAnomaly();

  if (isLoading) {
    return <InlineLoading description="Loading anomalies..." />;
  }

  const anomalies = data?.items ?? [];

  if (anomalies.length === 0) {
    return null;
  }

  const handleResolve = (anomalyId: string) => {
    resolveMutation.mutate(anomalyId);
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: "1rem",
        }}
      >
        <h4>Anomaly Alerts</h4>
        <Tag type="red" size="md">
          {anomalies.length} active
        </Tag>
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
        {anomalies.map((anomaly: AnomalyRecord) => {
          const config = SEVERITY_CONFIG[anomaly.severity] ?? SEVERITY_CONFIG.info;
          const SeverityIcon = config.icon;
          const details =
            typeof anomaly.details === "object" ? anomaly.details : {};
          const message =
            (details as Record<string, string>).message ??
            ANOMALY_TYPE_LABELS[anomaly.anomaly_type] ??
            anomaly.anomaly_type;

          return (
            <Tile key={anomaly.id} style={{ padding: "0.75rem 1rem" }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                }}
              >
                <div style={{ display: "flex", gap: "0.75rem", flex: 1 }}>
                  <SeverityIcon
                    size={20}
                    style={{
                      color:
                        anomaly.severity === "critical"
                          ? "var(--cds-support-error)"
                          : anomaly.severity === "warning"
                            ? "var(--cds-support-warning)"
                            : "var(--cds-support-info)",
                      marginTop: "0.125rem",
                      flexShrink: 0,
                    }}
                  />
                  <div style={{ flex: 1 }}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                        marginBottom: "0.25rem",
                        flexWrap: "wrap",
                      }}
                    >
                      <span style={{ fontWeight: 600 }}>
                        {ANOMALY_TYPE_LABELS[anomaly.anomaly_type] ??
                          anomaly.anomaly_type}
                      </span>
                      <Tag type={config.tagType} size="sm">
                        {config.label}
                      </Tag>
                      {anomaly.z_score > 0 && (
                        <Tag type="purple" size="sm">
                          z-score: {anomaly.z_score.toFixed(1)}
                        </Tag>
                      )}
                    </div>
                    <p
                      style={{
                        color: "var(--cds-text-secondary)",
                        fontSize: "0.875rem",
                        marginBottom: "0.25rem",
                      }}
                    >
                      {message}
                    </p>
                    <p
                      style={{
                        color: "var(--cds-text-helper)",
                        fontSize: "0.75rem",
                      }}
                    >
                      {formatTimestamp(anomaly.created_at)}
                    </p>
                  </div>
                </div>

                <Button
                  kind="ghost"
                  size="sm"
                  renderIcon={Checkmark}
                  iconDescription="Resolve"
                  hasIconOnly
                  onClick={() => handleResolve(anomaly.id)}
                  disabled={resolveMutation.isPending}
                  style={{ flexShrink: 0 }}
                />
              </div>
            </Tile>
          );
        })}
      </div>
    </div>
  );
}
