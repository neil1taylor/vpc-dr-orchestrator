import { Tile, Tag } from "@carbon/react";
import { useStorageMetrics } from "../../hooks/useDashboard";

const trendConfig = {
  increasing: { label: "Increasing", color: "red" as const, arrow: "\u2191" },
  stable: { label: "Stable", color: "green" as const, arrow: "\u2192" },
  decreasing: { label: "Decreasing", color: "blue" as const, arrow: "\u2193" },
};

export function StorageConsumption() {
  const { data: metrics, isLoading } = useStorageMetrics();

  if (isLoading || !metrics) return null;

  const usagePercent =
    metrics.capacity_gb > 0 ? Math.round((metrics.total_gb / metrics.capacity_gb) * 100) : 0;

  const trend = trendConfig[metrics.trend] ?? trendConfig.stable;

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
        <h4>Storage Consumption</h4>
        <Tag type={trend.color} size="sm">
          {trend.arrow} {trend.label}
        </Tag>
      </div>

      {/* Total usage with capacity bar */}
      <Tile style={{ marginBottom: "1rem" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "0.5rem",
          }}
        >
          <p style={{ fontWeight: 600 }}>Total Storage Used</p>
          <span style={{ fontWeight: 600 }}>
            {metrics.total_gb.toFixed(1)} GB / {metrics.capacity_gb.toFixed(0)} GB
          </span>
        </div>

        {/* Capacity bar */}
        <div style={{ marginBottom: "0.5rem" }}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              fontSize: "0.75rem",
              color: "var(--cds-text-secondary)",
            }}
          >
            <span>Usage</span>
            <span>{usagePercent}%</span>
          </div>
          <div
            style={{
              height: "8px",
              background: "var(--cds-layer-02)",
              borderRadius: "4px",
              marginTop: "0.25rem",
            }}
          >
            <div
              style={{
                height: "100%",
                width: `${Math.min(usagePercent, 100)}%`,
                background:
                  usagePercent > 90
                    ? "var(--cds-support-error)"
                    : usagePercent > 70
                      ? "var(--cds-support-warning)"
                      : "var(--cds-support-success)",
                borderRadius: "4px",
                transition: "width 0.3s",
              }}
            />
          </div>
        </div>
      </Tile>

      {/* Per-application breakdown */}
      {metrics.application_breakdown.length > 0 && (
        <Tile>
          <p style={{ fontWeight: 600, marginBottom: "0.75rem" }}>By Application</p>
          {metrics.application_breakdown.map((app) => {
            const appPercent =
              metrics.total_gb > 0 ? Math.round((app.storage_gb / metrics.total_gb) * 100) : 0;

            return (
              <div key={app.application_id} style={{ marginBottom: "0.5rem" }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    fontSize: "0.875rem",
                    marginBottom: "0.25rem",
                  }}
                >
                  <span>{app.application_name}</span>
                  <span style={{ color: "var(--cds-text-secondary)" }}>
                    {app.storage_gb.toFixed(1)} GB ({appPercent}%)
                  </span>
                </div>
                <div
                  style={{ height: "4px", background: "var(--cds-layer-02)", borderRadius: "2px" }}
                >
                  <div
                    style={{
                      height: "100%",
                      width: `${appPercent}%`,
                      background: "var(--cds-interactive)",
                      borderRadius: "2px",
                      transition: "width 0.3s",
                    }}
                  />
                </div>
              </div>
            );
          })}
        </Tile>
      )}
    </div>
  );
}
