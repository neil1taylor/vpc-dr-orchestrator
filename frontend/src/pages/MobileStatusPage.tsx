import { useEffect, useState } from "react";
import { Tile, Tag, InlineLoading } from "@carbon/react";
import { useDashboard } from "../hooks/useDashboard";
import { useAlerts } from "../hooks/useAlerts";
import { useApplications } from "../hooks/useApplications";
import { confidenceLabel, confidenceColor } from "../utils/confidence";
import type { Application, Alert } from "../types";

/**
 * Simple hook that returns true when the viewport is < 768px.
 * Falls back to true on SSR / environments without matchMedia.
 */
function useIsMobile(breakpoint = 768): boolean {
  const [isMobile, setIsMobile] = useState(() => {
    if (typeof window === "undefined") return true;
    return window.innerWidth < breakpoint;
  });

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mql = window.matchMedia(`(max-width: ${breakpoint - 1}px)`);
    const handler = (e: MediaQueryListEvent) => setIsMobile(e.matches);
    mql.addEventListener("change", handler);
    setIsMobile(mql.matches);
    return () => mql.removeEventListener("change", handler);
  }, [breakpoint]);

  return isMobile;
}

const severityTagType: Record<string, "red" | "magenta" | "blue" | "gray"> = {
  critical: "red",
  warning: "magenta",
  info: "blue",
};

export default function MobileStatusPage() {
  const isMobile = useIsMobile();

  const { data: dashboard, isLoading: dashLoading } = useDashboard();
  const { data: alerts, isLoading: alertsLoading } = useAlerts({ status: "active" });
  const { data: apps, isLoading: appsLoading } = useApplications();

  const containerStyle: React.CSSProperties = {
    maxWidth: isMobile ? "100%" : "480px",
    margin: "0 auto",
    padding: isMobile ? "0.75rem" : "1.5rem",
  };

  const headingStyle: React.CSSProperties = {
    fontSize: isMobile ? "1.5rem" : "1.25rem",
    fontWeight: 600,
    marginBottom: "1rem",
  };

  const subheadingStyle: React.CSSProperties = {
    fontSize: isMobile ? "1rem" : "0.875rem",
    fontWeight: 600,
    marginBottom: "0.75rem",
    marginTop: "1.5rem",
  };

  const metricLabelStyle: React.CSSProperties = {
    color: "var(--cds-text-secondary)",
    fontSize: isMobile ? "0.875rem" : "0.75rem",
    marginBottom: "0.25rem",
  };

  const metricValueStyle: React.CSSProperties = {
    fontSize: isMobile ? "2rem" : "1.5rem",
    fontWeight: 600,
    margin: "0.25rem 0",
  };

  const cardStyle: React.CSSProperties = {
    marginBottom: "0.75rem",
    padding: isMobile ? "1rem" : "0.75rem",
  };

  const isLoading = dashLoading || alertsLoading || appsLoading;

  if (isLoading) {
    return (
      <div style={containerStyle}>
        <InlineLoading description="Loading status..." />
      </div>
    );
  }

  const applicationList = apps?.items ?? apps ?? [];
  const alertList = Array.isArray(alerts) ? alerts : alerts?.items ?? [];
  const activeAlertCount = alertList.length;

  return (
    <div style={containerStyle}>
      <h2 style={headingStyle}>DR Status</h2>

      {/* Overall readiness */}
      <Tile style={{ ...cardStyle, textAlign: "center" }}>
        <p style={metricLabelStyle}>Overall DR Readiness</p>
        <h1
          style={{
            fontSize: isMobile ? "3rem" : "2.5rem",
            fontWeight: 600,
            margin: "0.5rem 0",
          }}
        >
          {dashboard?.average_confidence ?? 0}%
        </h1>
        <Tag
          type={confidenceColor(dashboard?.average_confidence ?? 0)}
          size="md"
        >
          {confidenceLabel(dashboard?.average_confidence ?? 0)}
        </Tag>
      </Tile>

      {/* Key metrics */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr 1fr",
          gap: "0.75rem",
          marginBottom: "0.75rem",
        }}
      >
        <Tile style={{ textAlign: "center", padding: isMobile ? "1rem 0.5rem" : "0.75rem" }}>
          <p style={metricLabelStyle}>Active Alerts</p>
          <p
            style={{
              ...metricValueStyle,
              color:
                activeAlertCount > 0
                  ? "var(--cds-support-error)"
                  : "var(--cds-support-success)",
            }}
          >
            {activeAlertCount}
          </p>
        </Tile>
        <Tile style={{ textAlign: "center", padding: isMobile ? "1rem 0.5rem" : "0.75rem" }}>
          <p style={metricLabelStyle}>Protected</p>
          <p style={{ ...metricValueStyle, color: "var(--cds-support-success)" }}>
            {dashboard?.protected_applications ?? 0}
          </p>
        </Tile>
        <Tile style={{ textAlign: "center", padding: isMobile ? "1rem 0.5rem" : "0.75rem" }}>
          <p style={metricLabelStyle}>At Risk</p>
          <p
            style={{
              ...metricValueStyle,
              color:
                (dashboard?.at_risk_applications ?? 0) > 0
                  ? "var(--cds-support-error)"
                  : undefined,
            }}
          >
            {dashboard?.at_risk_applications ?? 0}
          </p>
        </Tile>
      </div>

      {/* Application status cards */}
      <h3 style={subheadingStyle}>Applications</h3>
      {applicationList.length === 0 && (
        <Tile style={cardStyle}>
          <p style={{ color: "var(--cds-text-secondary)" }}>
            No applications configured.
          </p>
        </Tile>
      )}
      {applicationList.map((app: Application) => (
        <Tile key={app.id} style={cardStyle}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
            }}
          >
            <div>
              <p
                style={{
                  fontWeight: 600,
                  fontSize: isMobile ? "1rem" : "0.875rem",
                }}
              >
                {app.name}
              </p>
              <p
                style={{
                  color: "var(--cds-text-secondary)",
                  fontSize: isMobile ? "0.875rem" : "0.75rem",
                  marginTop: "0.25rem",
                }}
              >
                {app.status ?? "active"}
              </p>
            </div>
            <div style={{ textAlign: "right" }}>
              <p
                style={{
                  fontSize: isMobile ? "1.25rem" : "1rem",
                  fontWeight: 600,
                }}
              >
                {app.confidence_score ?? 0}%
              </p>
              <Tag
                type={confidenceColor(app.confidence_score ?? 0)}
                size="sm"
              >
                {confidenceLabel(app.confidence_score ?? 0)}
              </Tag>
            </div>
          </div>
        </Tile>
      ))}

      {/* Alerts */}
      <h3 style={subheadingStyle}>Active Alerts</h3>
      {alertList.length === 0 && (
        <Tile style={cardStyle}>
          <p style={{ color: "var(--cds-text-secondary)" }}>
            No active alerts. All systems nominal.
          </p>
        </Tile>
      )}
      {alertList.slice(0, 10).map((alert: Alert) => (
        <Tile key={alert.id} style={cardStyle}>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "flex-start",
              gap: "0.75rem",
            }}
          >
            <div style={{ flex: 1 }}>
              <div
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem",
                  marginBottom: "0.25rem",
                }}
              >
                <Tag
                  type={severityTagType[alert.severity] ?? "gray"}
                  size="sm"
                >
                  {alert.severity}
                </Tag>
              </div>
              <p
                style={{
                  fontWeight: 600,
                  fontSize: isMobile ? "0.9375rem" : "0.875rem",
                }}
              >
                {alert.title}
              </p>
              <p
                style={{
                  color: "var(--cds-text-secondary)",
                  fontSize: isMobile ? "0.8125rem" : "0.75rem",
                  marginTop: "0.25rem",
                }}
              >
                {alert.message}
              </p>
            </div>
          </div>
        </Tile>
      ))}

      {/* Footer */}
      <p
        style={{
          textAlign: "center",
          color: "var(--cds-text-secondary)",
          fontSize: "0.75rem",
          marginTop: "2rem",
          paddingBottom: "1rem",
        }}
      >
        Read-only status view. Use the full dashboard for management actions.
      </p>
    </div>
  );
}
