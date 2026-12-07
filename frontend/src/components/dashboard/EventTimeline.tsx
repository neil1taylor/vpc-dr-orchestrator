import { Tile, Tag } from "@carbon/react";
import { Activity, Camera, WarningAlt, Misuse, Bot } from "@carbon/icons-react";
import type { CarbonIconType } from "@carbon/icons-react";
import { useNavigate } from "react-router-dom";
import { useSystemEvents } from "../../hooks/useDashboard";
import { formatDate } from "../../utils/formatters";
import type { SystemEventType } from "../../types";

const eventConfig: Record<
  SystemEventType,
  { icon: CarbonIconType; color: string; tagColor: "green" | "blue" | "red" | "gray" | "purple" }
> = {
  recovery: { icon: Activity, color: "var(--cds-support-info)", tagColor: "blue" },
  snapshot: { icon: Camera, color: "var(--cds-support-success)", tagColor: "green" },
  alert: { icon: WarningAlt, color: "var(--cds-support-warning)", tagColor: "red" },
  drift: { icon: Misuse, color: "var(--cds-support-error)", tagColor: "purple" },
  agent: { icon: Bot, color: "var(--cds-text-secondary)", tagColor: "gray" },
};

const statusTagColor: Record<string, "green" | "blue" | "red" | "gray"> = {
  completed: "green",
  success: "green",
  running: "blue",
  in_progress: "blue",
  failed: "red",
  error: "red",
  pending: "gray",
  info: "gray",
  resolved: "green",
  detected: "red",
};

export function EventTimeline() {
  const navigate = useNavigate();
  const { data: events, isLoading } = useSystemEvents(20);

  if (isLoading || !events || events.length === 0) return null;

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
        <h4>Recent Events</h4>
        <a
          href="/alerts"
          onClick={(e) => {
            e.preventDefault();
            navigate("/alerts");
          }}
          style={{
            fontSize: "0.875rem",
            color: "var(--cds-link-primary)",
            cursor: "pointer",
            textDecoration: "none",
          }}
        >
          View All
        </a>
      </div>

      <Tile>
        <div style={{ display: "flex", flexDirection: "column", gap: "0" }}>
          {events.map((event, idx) => {
            const config = eventConfig[event.type] ?? eventConfig.agent;
            const IconComponent = config.icon;
            const tagColor = statusTagColor[event.status] ?? "gray";

            return (
              <div
                key={event.id}
                style={{
                  display: "flex",
                  alignItems: "flex-start",
                  gap: "0.75rem",
                  padding: "0.75rem 0",
                  borderBottom:
                    idx < events.length - 1 ? "1px solid var(--cds-border-subtle)" : "none",
                }}
              >
                {/* Timeline line + icon */}
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "center",
                    minWidth: "24px",
                    paddingTop: "2px",
                  }}
                >
                  <IconComponent size={16} />
                </div>

                {/* Event content */}
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "flex-start",
                      gap: "0.5rem",
                    }}
                  >
                    <p style={{ fontSize: "0.875rem", lineHeight: "1.4" }}>{event.description}</p>
                    <Tag type={tagColor} size="sm" style={{ flexShrink: 0 }}>
                      {event.status}
                    </Tag>
                  </div>
                  <div
                    style={{
                      display: "flex",
                      gap: "0.75rem",
                      marginTop: "0.25rem",
                      fontSize: "0.75rem",
                      color: "var(--cds-text-secondary)",
                    }}
                  >
                    <span>{formatDate(event.timestamp)}</span>
                    {event.application_name && <span>{event.application_name}</span>}
                    <Tag type={config.tagColor} size="sm">
                      {event.type}
                    </Tag>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </Tile>
    </div>
  );
}
