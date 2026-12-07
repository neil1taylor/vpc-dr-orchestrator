import { useState } from "react";
import { Tag, Modal, InlineLoading } from "@carbon/react";
import { useQuery } from "@tanstack/react-query";
import apiClient from "../../api/client";

interface DriftItem {
  category: string;
  action: string;
  severity: string;
  resource_name: string;
  details: string;
}

interface DriftResponse {
  id: string;
  application_id: string;
  status: "running" | "completed" | "failed";
  drifts_found: number;
  drifts_json: string;
  checked_at: string | null;
  created_at: string | null;
  updated_at: string | null;
}

interface DriftStatusProps {
  applicationId: string;
}

function useDriftStatus(applicationId: string) {
  return useQuery({
    queryKey: ["drift", applicationId],
    queryFn: () =>
      apiClient.get<DriftResponse>(`/applications/${applicationId}/drift`).then((r) => r.data),
    enabled: !!applicationId,
  });
}

export function DriftStatus({ applicationId }: DriftStatusProps) {
  const [modalOpen, setModalOpen] = useState(false);
  const { data: drift, isLoading } = useDriftStatus(applicationId);

  if (isLoading) {
    return <InlineLoading description="Checking drift..." />;
  }

  // Derive display status from backend fields
  const displayStatus: "clean" | "drifted" | "unknown" = !drift
    ? "unknown"
    : drift.status === "completed"
      ? drift.drifts_found > 0
        ? "drifted"
        : "clean"
      : drift.status === "failed"
        ? "unknown"
        : "unknown";

  // Parse drifts_json into DriftItem[]
  let driftItems: DriftItem[] = [];
  if (drift?.drifts_json) {
    try {
      driftItems = JSON.parse(drift.drifts_json);
    } catch {
      // Ignore parse errors
    }
  }

  const status = displayStatus;
  const changes = driftItems;

  const tagType = (): "green" | "red" | "gray" => {
    switch (status) {
      case "clean":
        return "green";
      case "drifted":
        return "red";
      default:
        return "gray";
    }
  };

  const tagLabel = (): string => {
    switch (status) {
      case "clean":
        return "Clean";
      case "drifted":
        return "Drifted";
      default:
        return "Unknown";
    }
  };

  return (
    <>
      <Tag
        type={tagType()}
        size="sm"
        onClick={() => setModalOpen(true)}
        style={{ cursor: "pointer" }}
      >
        {tagLabel()}
      </Tag>

      <Modal
        open={modalOpen}
        modalHeading="Drift Details"
        passiveModal
        onRequestClose={() => setModalOpen(false)}
      >
        {status === "clean" && (
          <p style={{ color: "var(--cds-text-secondary)" }}>
            No configuration drift detected. The DR configuration matches the expected state.
          </p>
        )}

        {status === "unknown" && (
          <p style={{ color: "var(--cds-text-secondary)" }}>
            Drift status is unknown. A drift check has not been completed for this application.
          </p>
        )}

        {status === "drifted" && changes.length > 0 && (
          <div>
            <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
              {changes.length} configuration change{changes.length !== 1 ? "s" : ""} detected that
              may affect DR readiness.
            </p>
            <div style={{ maxHeight: "400px", overflow: "auto" }}>
              {changes.map((change, idx) => (
                <div
                  key={idx}
                  style={{
                    padding: "0.75rem",
                    marginBottom: "0.5rem",
                    background: "var(--cds-layer-01)",
                    borderRadius: "4px",
                    borderLeft: `3px solid ${change.severity === "critical" ? "var(--cds-support-error)" : change.severity === "warning" ? "var(--cds-support-warning)" : "var(--cds-support-info)"}`,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      marginBottom: "0.25rem",
                    }}
                  >
                    <p style={{ fontWeight: 600 }}>{change.resource_name}</p>
                    <div style={{ display: "flex", gap: "0.25rem" }}>
                      <Tag type="gray" size="sm">
                        {change.category}
                      </Tag>
                      <Tag
                        type={
                          change.severity === "critical"
                            ? "red"
                            : change.severity === "warning"
                              ? "warm-gray"
                              : "blue"
                        }
                        size="sm"
                      >
                        {change.action}
                      </Tag>
                    </div>
                  </div>
                  <p
                    style={{
                      fontSize: "0.875rem",
                      color: "var(--cds-text-secondary)",
                      marginTop: "0.25rem",
                    }}
                  >
                    {change.details}
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}

        {drift?.checked_at && (
          <p style={{ fontSize: "0.75rem", color: "var(--cds-text-helper)", marginTop: "1rem" }}>
            Last checked: {new Date(drift.checked_at).toLocaleString()}
          </p>
        )}
      </Modal>
    </>
  );
}
