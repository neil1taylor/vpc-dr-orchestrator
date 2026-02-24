import { ClickableTile, Tag } from "@carbon/react";
import { ArrowRight } from "@carbon/icons-react";
import { useNavigate } from "react-router-dom";
import { ConfidenceScore } from "../common/ConfidenceScore";
import { StatusIndicator } from "../common/StatusIndicator";
import { useResources } from "../../hooks/useResources";
import { DR_TIERS, REGIONS } from "../../utils/constants";
import type { Application } from "../../types";

interface ApplicationCardProps {
  application: Application;
}

function regionLabel(name: string): string {
  const found = REGIONS.find((r) => r.name === name);
  return found ? found.displayName : name;
}

export function ApplicationCard({ application }: ApplicationCardProps) {
  const navigate = useNavigate();
  const tierInfo = DR_TIERS[application.tier];
  const { data: resourcesData } = useResources({
    application_id: application.id,
    page_size: 1,
  });
  const resourceCount = resourcesData?.total ?? 0;

  return (
    <ClickableTile
      onClick={() => navigate(`/applications/${application.id}`)}
      style={{ height: "100%" }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "start" }}>
        <h4>{application.name}</h4>
        <StatusIndicator status={application.status} />
      </div>
      {application.description && (
        <p
          style={{
            color: "var(--cds-text-secondary)",
            fontSize: "0.875rem",
            margin: "0.5rem 0",
            overflow: "hidden",
            textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }}
        >
          {application.description}
        </p>
      )}
      <div style={{ display: "flex", alignItems: "center", gap: "0.25rem", margin: "0.5rem 0" }}>
        <span style={{ fontSize: "0.875rem" }}>{regionLabel(application.source_region)}</span>
        <ArrowRight size={14} />
        <span style={{ fontSize: "0.875rem" }}>{regionLabel(application.target_region)}</span>
      </div>
      <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", marginTop: "0.75rem" }}>
        <Tag
          type={
            tierInfo.color === "gray"
              ? "gray"
              : tierInfo.color === "blue"
                ? "blue"
                : tierInfo.color === "purple"
                  ? "purple"
                  : "green"
          }
          size="sm"
        >
          {tierInfo.label}
        </Tag>
        {resourceCount > 0 && (
          <Tag type="outline" size="sm">
            {resourceCount} resource{resourceCount !== 1 ? "s" : ""}
          </Tag>
        )}
        <ConfidenceScore score={application.confidence_score} />
      </div>
    </ClickableTile>
  );
}
