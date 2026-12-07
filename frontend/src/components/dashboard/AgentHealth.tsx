import { Tile, Tag, Button, InlineLoading } from "@carbon/react";
import { Renew } from "@carbon/icons-react";
import { useAgents } from "../../hooks/useAgents";
import { useQueryClient } from "@tanstack/react-query";
import { formatDate } from "../../utils/formatters";
import type { AgentStatus } from "../../types";

const statusConfig: Record<AgentStatus, { color: "green" | "red" | "gray"; label: string }> = {
  online: { color: "green", label: "Online" },
  degraded: { color: "gray", label: "Degraded" },
  offline: { color: "red", label: "Offline" },
};

export function AgentHealth() {
  const { data: agents, isLoading, isFetching } = useAgents();
  const queryClient = useQueryClient();

  const handleRefresh = () => {
    queryClient.invalidateQueries({ queryKey: ["agents"] });
  };

  if (isLoading) {
    return (
      <Tile>
        <InlineLoading description="Loading agent status..." />
      </Tile>
    );
  }

  if (!agents || agents.length === 0) {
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
          <h4>DR Agents</h4>
          <Button
            kind="ghost"
            size="sm"
            renderIcon={Renew}
            iconDescription="Refresh"
            onClick={handleRefresh}
            disabled={isFetching}
          >
            Refresh
          </Button>
        </div>
        <Tile>
          <p style={{ color: "var(--cds-text-secondary)" }}>
            No DR agents deployed. Agents are required for Critical and Always On tiers.
          </p>
        </Tile>
      </div>
    );
  }

  const onlineCount = agents.filter((a) => a.status === "online").length;
  const degradedCount = agents.filter((a) => a.status === "degraded").length;
  const offlineCount = agents.filter((a) => a.status === "offline").length;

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
        <h4>DR Agents</h4>
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          {isFetching && <InlineLoading description="" />}
          <Button
            kind="ghost"
            size="sm"
            renderIcon={Renew}
            iconDescription="Refresh"
            onClick={handleRefresh}
            disabled={isFetching}
          >
            Refresh
          </Button>
        </div>
      </div>

      {/* Status summary counts */}
      <div style={{ display: "flex", gap: "1rem", marginBottom: "1rem" }}>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Online</p>
          <h3 style={{ color: "var(--cds-support-success)" }}>{onlineCount}</h3>
        </Tile>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Degraded</p>
          <h3 style={{ color: "var(--cds-support-warning)" }}>{degradedCount}</h3>
        </Tile>
        <Tile style={{ flex: 1, textAlign: "center" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Offline</p>
          <h3 style={{ color: "var(--cds-support-error)" }}>{offlineCount}</h3>
        </Tile>
      </div>

      {/* Agent list */}
      {agents.map((agent) => {
        const config = statusConfig[agent.status] ?? statusConfig.offline;
        return (
          <Tile key={agent.id} style={{ marginBottom: "0.5rem" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <div>
                <p style={{ fontWeight: 600 }}>{agent.name}</p>
                <p
                  style={{
                    fontSize: "0.75rem",
                    color: "var(--cds-text-secondary)",
                    marginTop: "0.25rem",
                  }}
                >
                  VSI: {agent.vsi_id} | {agent.region} | v{agent.version}
                </p>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <span style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                  {agent.last_heartbeat ? formatDate(agent.last_heartbeat) : "No heartbeat"}
                </span>
                <Tag type={config.color} size="sm">
                  {config.label}
                </Tag>
              </div>
            </div>
          </Tile>
        );
      })}
    </div>
  );
}
