import { useState, useEffect, useCallback } from "react";
import {
  Button,
  Tile,
  Tag,
  InlineLoading,
  InlineNotification,
  Stack,
} from "@carbon/react";
import { Play, Stop } from "@carbon/icons-react";
import apiClient from "../../api/client";

interface ReplicationStream {
  replication_id: string;
  application_id: string;
  replication_type: "db_streaming" | "file_sync" | "block_mirror";
  status: "initializing" | "active" | "lagging" | "failed" | "stopped";
  lag_seconds: number | null;
  lag_bytes: number | null;
  agent_id: string | null;
  created_at: string;
  updated_at: string;
}

interface ContinuousReplicationStatusProps {
  applicationId: string;
}

const LAG_WARNING_SECONDS = 30;
const LAG_CRITICAL_SECONDS = 60;

const statusTagConfig: Record<
  ReplicationStream["status"],
  { type: "green" | "blue" | "red" | "gray" | "magenta"; label: string }
> = {
  active: { type: "green", label: "Active" },
  lagging: { type: "magenta", label: "Lagging" },
  initializing: { type: "blue", label: "Initializing" },
  failed: { type: "red", label: "Failed" },
  stopped: { type: "gray", label: "Stopped" },
};

const replicationTypeLabels: Record<string, string> = {
  db_streaming: "Database Streaming",
  file_sync: "File Sync",
  block_mirror: "Block Mirror",
};

function formatLagSeconds(seconds: number | null): string {
  if (seconds === null || seconds === undefined) return "-";
  if (seconds < 1) return "< 1s";
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.floor(seconds % 60)}s`;
  return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
}

function formatLagBytes(bytes: number | null): string {
  if (bytes === null || bytes === undefined) return "-";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(2)} GB`;
}

function getLagSeverity(seconds: number | null): "normal" | "warning" | "critical" {
  if (seconds === null) return "normal";
  if (seconds >= LAG_CRITICAL_SECONDS) return "critical";
  if (seconds >= LAG_WARNING_SECONDS) return "warning";
  return "normal";
}

export function ContinuousReplicationStatus({
  applicationId,
}: ContinuousReplicationStatusProps) {
  const [streams, setStreams] = useState<ReplicationStream[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchStatus = useCallback(async () => {
    try {
      const response = await apiClient.get<ReplicationStream[]>(
        `/applications/${applicationId}/continuous-replication`
      );
      setStreams(response.data);
    } catch (err) {
      if ((err as { response?: { status: number } }).response?.status === 404) {
        setStreams([]);
      } else {
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load replication status"
        );
      }
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    fetchStatus();
  }, [fetchStatus]);

  // Poll every 10 seconds for lag updates when there are active streams
  useEffect(() => {
    const hasActiveStreams = streams.some(
      (s) => s.status === "active" || s.status === "lagging" || s.status === "initializing"
    );
    if (!hasActiveStreams) return;

    const interval = setInterval(fetchStatus, 10000);
    return () => clearInterval(interval);
  }, [streams, fetchStatus]);

  const handleStart = async (replicationId: string) => {
    setActionLoading(replicationId);
    setError(null);
    try {
      await apiClient.post(
        `/applications/${applicationId}/continuous-replication/${replicationId}/start`
      );
      await fetchStatus();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to start replication"
      );
    } finally {
      setActionLoading(null);
    }
  };

  const handleStop = async (replicationId: string) => {
    setActionLoading(replicationId);
    setError(null);
    try {
      await apiClient.post(
        `/applications/${applicationId}/continuous-replication/${replicationId}/stop`
      );
      await fetchStatus();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to stop replication"
      );
    } finally {
      setActionLoading(null);
    }
  };

  if (loading) {
    return <InlineLoading description="Loading replication status..." />;
  }

  return (
    <div>
      <Stack gap={6}>
        <div>
          <h4>Continuous Replication</h4>
          <p style={{ color: "var(--cds-text-secondary)", marginTop: "0.25rem" }}>
            Near-zero RPO replication streams for the Always On tier.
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

        {streams.length === 0 && (
          <Tile>
            <p style={{ color: "var(--cds-text-secondary)", textAlign: "center", padding: "1.5rem" }}>
              No continuous replication streams configured for this application.
            </p>
          </Tile>
        )}

        {streams.map((stream) => {
          const tagInfo = statusTagConfig[stream.status] ?? statusTagConfig.stopped;
          const lagSeverity = getLagSeverity(stream.lag_seconds);
          const isActionTarget = actionLoading === stream.replication_id;
          const isRunning = stream.status === "active" || stream.status === "lagging";
          const canStart =
            stream.status === "stopped" ||
            stream.status === "initializing" ||
            stream.status === "failed";

          return (
            <Tile key={stream.replication_id} style={{ marginBottom: "0.5rem" }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                }}
              >
                <div style={{ flex: 1 }}>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: "0.5rem",
                      marginBottom: "0.5rem",
                    }}
                  >
                    <p style={{ fontWeight: 600 }}>
                      {replicationTypeLabels[stream.replication_type] ??
                        stream.replication_type}
                    </p>
                    <Tag type={tagInfo.type} size="sm">
                      {tagInfo.label}
                    </Tag>
                  </div>

                  {/* Lag metrics */}
                  <div
                    style={{
                      display: "flex",
                      gap: "2rem",
                      marginBottom: "0.25rem",
                    }}
                  >
                    <div>
                      <p
                        style={{
                          fontSize: "0.75rem",
                          color: "var(--cds-text-secondary)",
                        }}
                      >
                        Time Lag
                      </p>
                      <p
                        style={{
                          fontWeight: 600,
                          fontSize: "1.25rem",
                          color:
                            lagSeverity === "critical"
                              ? "var(--cds-support-error)"
                              : lagSeverity === "warning"
                                ? "var(--cds-support-warning)"
                                : "var(--cds-text-primary)",
                        }}
                      >
                        {formatLagSeconds(stream.lag_seconds)}
                      </p>
                    </div>
                    <div>
                      <p
                        style={{
                          fontSize: "0.75rem",
                          color: "var(--cds-text-secondary)",
                        }}
                      >
                        Data Lag
                      </p>
                      <p style={{ fontWeight: 600, fontSize: "1.25rem" }}>
                        {formatLagBytes(stream.lag_bytes)}
                      </p>
                    </div>
                  </div>

                  {/* Lag threshold warning */}
                  {lagSeverity === "warning" && (
                    <InlineNotification
                      kind="warning"
                      title="Lag increasing"
                      subtitle={`Replication lag is ${formatLagSeconds(stream.lag_seconds)}. Threshold: ${LAG_CRITICAL_SECONDS}s.`}
                      lowContrast
                      hideCloseButton
                      style={{ marginTop: "0.5rem" }}
                    />
                  )}
                  {lagSeverity === "critical" && (
                    <InlineNotification
                      kind="error"
                      title="Lag threshold exceeded"
                      subtitle={`Replication lag of ${formatLagSeconds(stream.lag_seconds)} exceeds the ${LAG_CRITICAL_SECONDS}s threshold. RPO may be at risk.`}
                      lowContrast
                      hideCloseButton
                      style={{ marginTop: "0.5rem" }}
                    />
                  )}

                  <p
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--cds-text-helper)",
                      marginTop: "0.5rem",
                    }}
                  >
                    Last updated: {new Date(stream.updated_at).toLocaleString()}
                  </p>
                </div>

                {/* Start / Stop buttons */}
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "0.5rem",
                  }}
                >
                  {canStart && (
                    <Button
                      kind="primary"
                      size="sm"
                      renderIcon={Play}
                      onClick={() => handleStart(stream.replication_id)}
                      disabled={isActionTarget}
                    >
                      {isActionTarget ? "Starting..." : "Start"}
                    </Button>
                  )}
                  {isRunning && (
                    <Button
                      kind="danger--tertiary"
                      size="sm"
                      renderIcon={Stop}
                      onClick={() => handleStop(stream.replication_id)}
                      disabled={isActionTarget}
                    >
                      {isActionTarget ? "Stopping..." : "Stop"}
                    </Button>
                  )}
                </div>
              </div>
            </Tile>
          );
        })}
      </Stack>
    </div>
  );
}
