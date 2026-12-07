import { Grid, Column, Tile, Tag, Button } from "@carbon/react";
import { useReplicationStatus, useTakeSnapshot } from "../../hooks/useReplication";

export function ReplicationHealth() {
  const { data: statuses } = useReplicationStatus();
  const takeSnapshot = useTakeSnapshot();

  if (!statuses || statuses.length === 0) return null;

  return (
    <div>
      <h4 style={{ marginBottom: "1rem" }}>Replication Health</h4>
      <Grid narrow>
        {statuses.map((rs) => {
          const rpoPercent =
            rs.rpo_actual_hours != null && rs.rpo_target_hours > 0
              ? Math.min(100, Math.round((rs.rpo_actual_hours / rs.rpo_target_hours) * 100))
              : 0;

          return (
            <Column key={rs.application_id} lg={8} md={8} sm={4}>
              <Tile style={{ marginBottom: "0.5rem" }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: "0.5rem",
                  }}
                >
                  <p style={{ fontWeight: 600 }}>{rs.application_name}</p>
                  <Tag
                    type={
                      rs.status === "protected" ? "green" : rs.status === "at_risk" ? "red" : "gray"
                    }
                    size="sm"
                  >
                    {rs.status}
                  </Tag>
                </div>

                {/* RPO bar */}
                <div style={{ marginBottom: "0.5rem" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: "0.75rem",
                      color: "var(--cds-text-secondary)",
                    }}
                  >
                    <span>
                      RPO: {rs.rpo_actual_hours != null ? `${rs.rpo_actual_hours}h` : "—"} /{" "}
                      {rs.rpo_target_hours}h
                    </span>
                    <span>{rpoPercent}%</span>
                  </div>
                  <div
                    style={{
                      height: "4px",
                      background: "var(--cds-layer-02)",
                      borderRadius: "2px",
                      marginTop: "0.25rem",
                    }}
                  >
                    <div
                      style={{
                        height: "100%",
                        width: `${rpoPercent}%`,
                        background:
                          rpoPercent > 100
                            ? "var(--cds-support-error)"
                            : rpoPercent > 80
                              ? "var(--cds-support-warning)"
                              : "var(--cds-support-success)",
                        borderRadius: "2px",
                        transition: "width 0.3s",
                      }}
                    />
                  </div>
                </div>

                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    fontSize: "0.75rem",
                    color: "var(--cds-text-secondary)",
                  }}
                >
                  <div>
                    <span>
                      Last:{" "}
                      {rs.last_snapshot_at
                        ? new Date(rs.last_snapshot_at).toLocaleString()
                        : "Never"}
                    </span>
                    <span style={{ marginLeft: "1rem" }}>
                      Next:{" "}
                      {rs.next_snapshot_at ? new Date(rs.next_snapshot_at).toLocaleString() : "—"}
                    </span>
                  </div>
                  <Button
                    kind="ghost"
                    size="sm"
                    onClick={() => takeSnapshot.mutate(rs.application_id)}
                    disabled={takeSnapshot.isPending}
                  >
                    Snapshot Now
                  </Button>
                </div>
              </Tile>
            </Column>
          );
        })}
      </Grid>
    </div>
  );
}
