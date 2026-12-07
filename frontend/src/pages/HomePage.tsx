import { useState } from "react";
import { Grid, Column, Tile, ClickableTile, InlineLoading, Toggle } from "@carbon/react";
import { useNavigate } from "react-router-dom";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { ConfidenceDashboard } from "../components/dashboard/ConfidenceDashboard";
import { ReplicationHealth } from "../components/dashboard/ReplicationHealth";
import { CostSummary } from "../components/dashboard/CostSummary";
import { AgentHealth } from "../components/dashboard/AgentHealth";
import { SnapshotMetrics } from "../components/dashboard/SnapshotMetrics";
import { StorageConsumption } from "../components/dashboard/StorageConsumption";
import { EventTimeline } from "../components/dashboard/EventTimeline";
import { useDashboard } from "../hooks/useDashboard";
import { useAccounts } from "../hooks/useSettings";
import { formatCurrency } from "../utils/formatters";

export default function HomePage() {
  const navigate = useNavigate();
  const [showOps, setShowOps] = useState(false);
  const { data: dashboard, isLoading: dashLoading } = useDashboard();
  const { data: accounts, isLoading: acctLoading } = useAccounts();

  const isLoading = dashLoading || acctLoading;
  const hasAccounts = accounts && accounts.length > 0;
  const hasApps = dashboard && dashboard.total_applications > 0;

  if (isLoading) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle="DR confidence overview" />
        <InlineLoading description="Loading dashboard..." />
      </>
    );
  }

  if (!hasAccounts) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle="DR confidence overview" />
        <EmptyState
          title="Welcome to DR Orchestrator"
          description="Connect your IBM Cloud account to get started."
          actionLabel="Connect Account"
          onAction={() => navigate("/settings")}
        />
      </>
    );
  }

  if (!hasApps) {
    return (
      <>
        <PageHeader title="Dashboard" subtitle="DR confidence overview" />
        <EmptyState
          title="No applications configured"
          description="Create your first application group to see DR confidence metrics."
          actionLabel="Create Application"
          onAction={() => navigate("/applications")}
        />
      </>
    );
  }

  return (
    <>
      <PageHeader title="Dashboard" subtitle="DR confidence overview" />

      {/* Summary tiles */}
      <Grid narrow>
        <Column lg={4} md={4} sm={4}>
          <ClickableTile onClick={() => navigate("/applications")} style={{ height: "100%" }}>
            <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
              Total Applications
            </p>
            <h2 style={{ margin: "0.5rem 0" }}>{dashboard.total_applications}</h2>
          </ClickableTile>
        </Column>
        <Column lg={4} md={4} sm={4}>
          <Tile style={{ height: "100%" }}>
            <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>Protected</p>
            <h2 style={{ margin: "0.5rem 0" }}>{dashboard.protected_applications}</h2>
            <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
              {dashboard.total_applications > 0
                ? `${Math.round((dashboard.protected_applications / dashboard.total_applications) * 100)}%`
                : "0%"}{" "}
              of total
            </p>
          </Tile>
        </Column>
        <Column lg={4} md={4} sm={4}>
          <Tile style={{ height: "100%" }}>
            <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
              Avg Confidence
            </p>
            <h2 style={{ margin: "0.5rem 0" }}>{dashboard.average_confidence}%</h2>
          </Tile>
        </Column>
        <Column lg={4} md={4} sm={4}>
          <ClickableTile onClick={() => navigate("/alerts")} style={{ height: "100%" }}>
            <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
              Active Alerts
            </p>
            <h2
              style={{
                margin: "0.5rem 0",
                color: dashboard.active_alerts > 0 ? "var(--cds-support-error)" : undefined,
              }}
            >
              {dashboard.active_alerts}
            </h2>
          </ClickableTile>
        </Column>
      </Grid>

      {/* Estimated Cost */}
      {dashboard.estimated_monthly_cost > 0 && (
        <Tile style={{ marginTop: "1rem" }}>
          <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
            Estimated Monthly DR Cost
          </p>
          <h3 style={{ marginTop: "0.25rem" }}>
            {formatCurrency(dashboard.estimated_monthly_cost)}
          </h3>
        </Tile>
      )}

      {/* Confidence Dashboard */}
      <div style={{ marginTop: "2rem" }}>
        <ConfidenceDashboard />
      </div>

      {/* Replication Health */}
      <div style={{ marginTop: "2rem" }}>
        <ReplicationHealth />
      </div>

      {/* Cost Summary */}
      <div style={{ marginTop: "2rem" }}>
        <CostSummary />
      </div>

      {/* Operational Dashboard Toggle */}
      <div style={{ marginTop: "2rem", display: "flex", alignItems: "center", gap: "1rem" }}>
        <h3>Operational View</h3>
        <Toggle
          id="ops-toggle"
          labelA="Off"
          labelB="On"
          toggled={showOps}
          onToggle={() => setShowOps(!showOps)}
          size="sm"
        />
      </div>

      {showOps && (
        <Grid narrow style={{ marginTop: "1rem" }}>
          <Column lg={8} md={8} sm={4}>
            <SnapshotMetrics />
          </Column>
          <Column lg={8} md={8} sm={4}>
            <StorageConsumption />
          </Column>
          <Column lg={8} md={8} sm={4}>
            <AgentHealth />
          </Column>
          <Column lg={8} md={8} sm={4}>
            <EventTimeline />
          </Column>
        </Grid>
      )}
    </>
  );
}
