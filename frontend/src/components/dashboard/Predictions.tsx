import { useState } from "react";
import type { CarbonIconType } from "@carbon/icons-react";
import { Tile, Tag, Button, InlineLoading, InlineNotification } from "@carbon/react";
import { WarningAlt, DataCheck, CloudMonitoring, Time } from "@carbon/icons-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import apiClient from "../../api/client";

// ---- Types ----

interface Prediction {
  id: string;
  application_id: string | null;
  resource_id: string | null;
  prediction_type: string;
  probability: number;
  predicted_at: string;
  confidence: number;
  factors: string; // JSON string
  recommendation: string;
  resolved: boolean;
  created_at: string;
}

// ---- API calls ----

function fetchPredictions(applicationId?: string): Promise<Prediction[]> {
  const params: Record<string, string> = {};
  if (applicationId) params.application_id = applicationId;
  return apiClient.get<Prediction[]>("/reports/predictions", { params }).then((r) => r.data);
}

function dismissPrediction(id: string): Promise<Prediction> {
  return apiClient.post<Prediction>(`/reports/predictions/${id}/resolve`).then((r) => r.data);
}

// ---- Helpers ----

const TYPE_LABELS: Record<string, string> = {
  rpo_breach: "RPO Breach Risk",
  capacity_exhaustion: "Capacity Exhaustion",
  snapshot_failure: "Snapshot Failure Risk",
  replication_lag: "Replication Lag",
};

const TYPE_ICONS: Record<string, CarbonIconType> = {
  rpo_breach: Time,
  capacity_exhaustion: CloudMonitoring,
  snapshot_failure: WarningAlt,
  replication_lag: DataCheck,
};

function probabilityTagType(p: number): "red" | "magenta" | "blue" {
  if (p >= 0.8) return "red";
  if (p >= 0.5) return "magenta";
  return "blue";
}

function probabilityLabel(p: number): string {
  return `${Math.round(p * 100)}%`;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

function parseFactors(factorsJson: string): string[] {
  try {
    return JSON.parse(factorsJson);
  } catch {
    return [];
  }
}

// ---- Component ----

interface PredictionsProps {
  applicationId?: string;
}

export function Predictions({ applicationId }: PredictionsProps) {
  const queryClient = useQueryClient();

  const {
    data: predictions,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ["predictions", applicationId],
    queryFn: () => fetchPredictions(applicationId),
    refetchInterval: 60_000,
  });

  const dismiss = useMutation({
    mutationFn: dismissPrediction,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["predictions"] }),
  });

  const [expandedId, setExpandedId] = useState<string | null>(null);

  if (isLoading) {
    return <InlineLoading description="Loading predictions..." />;
  }

  if (isError) {
    return (
      <InlineNotification
        kind="error"
        title="Error"
        subtitle="Failed to load predictions"
        lowContrast
      />
    );
  }

  const items = predictions ?? [];

  if (items.length === 0) {
    return (
      <Tile>
        <div style={{ textAlign: "center", padding: "1.5rem" }}>
          <DataCheck
            size={32}
            style={{ color: "var(--cds-support-success)", marginBottom: "0.5rem" }}
          />
          <p style={{ fontWeight: 600 }}>No active predictions</p>
          <p
            style={{
              color: "var(--cds-text-secondary)",
              fontSize: "0.875rem",
              marginTop: "0.25rem",
            }}
          >
            All systems are operating within normal parameters.
          </p>
        </div>
      </Tile>
    );
  }

  // Group by type
  const grouped: Record<string, Prediction[]> = {};
  for (const p of items) {
    const key = p.prediction_type;
    if (!grouped[key]) grouped[key] = [];
    grouped[key].push(p);
  }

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
        <h4>Predictions</h4>
        <Tag type="gray" size="sm">
          {items.length} active
        </Tag>
      </div>

      {Object.entries(grouped).map(([type, preds]) => {
        const IconComponent = TYPE_ICONS[type] ?? WarningAlt;
        const label = TYPE_LABELS[type] ?? type;

        return (
          <div key={type} style={{ marginBottom: "1.5rem" }}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "0.5rem",
                marginBottom: "0.5rem",
              }}
            >
              <IconComponent size={20} />
              <span style={{ fontWeight: 600 }}>{label}</span>
              <Tag type="gray" size="sm">
                {preds.length}
              </Tag>
            </div>

            {preds.map((pred) => {
              const isExpanded = expandedId === pred.id;
              const factors = parseFactors(pred.factors);
              const tagType = probabilityTagType(pred.probability);

              return (
                <Tile
                  key={pred.id}
                  style={{
                    marginBottom: "0.5rem",
                    cursor: "pointer",
                    border:
                      pred.probability >= 0.8
                        ? "1px solid var(--cds-support-error)"
                        : pred.probability >= 0.5
                          ? "1px solid var(--cds-support-warning)"
                          : undefined,
                  }}
                  onClick={() => setExpandedId(isExpanded ? null : pred.id)}
                >
                  {/* Summary row */}
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <div style={{ flex: 1 }}>
                      <p style={{ fontWeight: 600, fontSize: "0.875rem" }}>
                        {pred.recommendation.slice(0, 100)}
                        {pred.recommendation.length > 100 ? "..." : ""}
                      </p>
                      <p
                        style={{
                          color: "var(--cds-text-secondary)",
                          fontSize: "0.75rem",
                          marginTop: "0.25rem",
                        }}
                      >
                        Predicted: {formatDate(pred.predicted_at)}
                      </p>
                    </div>

                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                        flexShrink: 0,
                      }}
                    >
                      {/* Probability bar */}
                      <div
                        style={{
                          width: "60px",
                          height: "8px",
                          background: "var(--cds-layer-02)",
                          borderRadius: "4px",
                          overflow: "hidden",
                        }}
                      >
                        <div
                          style={{
                            width: `${pred.probability * 100}%`,
                            height: "100%",
                            background:
                              pred.probability >= 0.8
                                ? "var(--cds-support-error)"
                                : pred.probability >= 0.5
                                  ? "var(--cds-support-warning)"
                                  : "var(--cds-support-info)",
                            borderRadius: "4px",
                          }}
                        />
                      </div>
                      <Tag type={tagType} size="sm">
                        {probabilityLabel(pred.probability)}
                      </Tag>
                    </div>
                  </div>

                  {/* Expanded details */}
                  {isExpanded && (
                    <div
                      style={{
                        marginTop: "1rem",
                        paddingTop: "1rem",
                        borderTop: "1px solid var(--cds-border-subtle)",
                      }}
                      onClick={(e) => e.stopPropagation()}
                    >
                      <p style={{ fontSize: "0.875rem", marginBottom: "0.75rem" }}>
                        {pred.recommendation}
                      </p>

                      {factors.length > 0 && (
                        <div style={{ marginBottom: "0.75rem" }}>
                          <p
                            style={{
                              fontWeight: 600,
                              fontSize: "0.75rem",
                              color: "var(--cds-text-secondary)",
                              marginBottom: "0.25rem",
                            }}
                          >
                            Contributing factors
                          </p>
                          <ul
                            style={{
                              margin: 0,
                              paddingLeft: "1.25rem",
                              fontSize: "0.8125rem",
                            }}
                          >
                            {factors.map((f, idx) => (
                              <li
                                key={idx}
                                style={{
                                  color: "var(--cds-text-secondary)",
                                  marginBottom: "0.125rem",
                                }}
                              >
                                {f}
                              </li>
                            ))}
                          </ul>
                        </div>
                      )}

                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                        }}
                      >
                        <span
                          style={{
                            fontSize: "0.75rem",
                            color: "var(--cds-text-secondary)",
                          }}
                        >
                          Confidence: {Math.round(pred.confidence * 100)}%
                        </span>
                        <Button
                          kind="ghost"
                          size="sm"
                          onClick={() => dismiss.mutate(pred.id)}
                          disabled={dismiss.isPending}
                        >
                          {dismiss.isPending ? "Dismissing..." : "Dismiss"}
                        </Button>
                      </div>
                    </div>
                  )}
                </Tile>
              );
            })}
          </div>
        );
      })}
    </div>
  );
}
