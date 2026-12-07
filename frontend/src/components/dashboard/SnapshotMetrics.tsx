import { Tile, Tag } from "@carbon/react";
import { useSnapshotMetrics } from "../../hooks/useDashboard";

export function SnapshotMetrics() {
  const { data: metrics, isLoading } = useSnapshotMetrics();

  if (isLoading || !metrics) return null;

  const maxCount = Math.max(...metrics.daily_counts.map((d) => d.count), 1);

  return (
    <div>
      <h4 style={{ marginBottom: "1rem" }}>Snapshot Metrics</h4>

      {/* Summary stats */}
      <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem" }}>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Total Snapshots</p>
          <h3>{metrics.total_snapshots.toLocaleString()}</h3>
        </Tile>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Success Rate</p>
          <h3>
            <Tag
              type={
                metrics.success_rate >= 95 ? "green" : metrics.success_rate >= 80 ? "gray" : "red"
              }
              size="md"
            >
              {metrics.success_rate.toFixed(1)}%
            </Tag>
          </h3>
        </Tile>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Today</p>
          <h3>{metrics.snapshots_today}</h3>
        </Tile>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>This Week</p>
          <h3>{metrics.snapshots_this_week}</h3>
        </Tile>
      </div>

      {/* Daily bar chart (last 7 days) */}
      <Tile>
        <p style={{ fontWeight: 600, marginBottom: "0.75rem" }}>
          Daily Snapshot Counts (Last 7 Days)
        </p>
        <div style={{ display: "flex", alignItems: "flex-end", gap: "0.5rem", height: "120px" }}>
          {metrics.daily_counts.map((day) => {
            const heightPct = maxCount > 0 ? (day.count / maxCount) * 100 : 0;
            const dateLabel = new Date(day.date).toLocaleDateString("en-US", {
              weekday: "short",
              month: "short",
              day: "numeric",
            });

            return (
              <div
                key={day.date}
                style={{
                  flex: 1,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  height: "100%",
                  justifyContent: "flex-end",
                }}
              >
                <span
                  style={{
                    fontSize: "0.625rem",
                    color: "var(--cds-text-secondary)",
                    marginBottom: "0.25rem",
                  }}
                >
                  {day.count}
                </span>
                <div
                  style={{
                    width: "100%",
                    maxWidth: "48px",
                    height: `${Math.max(heightPct, 2)}%`,
                    background: "var(--cds-interactive)",
                    borderRadius: "2px 2px 0 0",
                    transition: "height 0.3s",
                    minHeight: "2px",
                  }}
                />
                <span
                  style={{
                    fontSize: "0.625rem",
                    color: "var(--cds-text-secondary)",
                    marginTop: "0.25rem",
                    whiteSpace: "nowrap",
                  }}
                >
                  {dateLabel}
                </span>
              </div>
            );
          })}
        </div>
      </Tile>
    </div>
  );
}
