import { Grid, Column, Tile, Tag } from "@carbon/react";
import { useNavigate } from "react-router-dom";
import { useApplications } from "../../hooks/useApplications";
import { confidenceLabel, confidenceColor } from "../../utils/confidence";
import { DR_TIERS } from "../../utils/constants";
import type { DRTier } from "../../types";

export function ConfidenceDashboard() {
  const navigate = useNavigate();
  const { data } = useApplications();
  const apps = data?.items ?? [];

  if (apps.length === 0) return null;

  const avgScore =
    apps.length > 0
      ? Math.round(apps.reduce((sum, a) => sum + a.confidence_score, 0) / apps.length)
      : 0;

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
        <h4>DR Confidence</h4>
        <Tag type={confidenceColor(avgScore)} size="md">
          Overall: {avgScore}% — {confidenceLabel(avgScore)}
        </Tag>
      </div>
      <Grid narrow>
        {apps.map((app) => {
          const tier = DR_TIERS[app.tier as DRTier];
          const score = app.confidence_score;
          let statusText = "Protected and healthy";
          if (score < 25) statusText = "Needs immediate attention";
          else if (score < 50) statusText = "Configuration incomplete";
          else if (score < 75) statusText = "Good, some improvements possible";

          return (
            <Column key={app.id} lg={8} md={8} sm={4}>
              <Tile
                style={{ marginBottom: "0.5rem", cursor: "pointer" }}
                onClick={() => navigate(`/applications/${app.id}`)}
              >
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "flex-start",
                  }}
                >
                  <div>
                    <p style={{ fontWeight: 600, marginBottom: "0.25rem" }}>{app.name}</p>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      {tier.label} tier — {statusText}
                    </p>
                  </div>
                  <Tag type={confidenceColor(score)} size="sm">
                    {score}%
                  </Tag>
                </div>
              </Tile>
            </Column>
          );
        })}
      </Grid>
    </div>
  );
}
