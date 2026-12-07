import { Tile, Button, Tag } from "@carbon/react";
import { useCostRecommendations } from "../../hooks/useDashboard";
import { formatCurrency } from "../../utils/formatters";

const priorityConfig: Record<string, { color: "red" | "gray" | "blue"; label: string }> = {
  high: { color: "red", label: "High Priority" },
  medium: { color: "gray", label: "Medium Priority" },
  low: { color: "blue", label: "Low Priority" },
};

export function CostRecommendations() {
  const { data: recommendations, isLoading } = useCostRecommendations();

  if (isLoading || !recommendations || recommendations.length === 0) return null;

  const totalSavings = recommendations.reduce((sum, r) => sum + r.estimated_savings_monthly, 0);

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
        <h4>Cost Optimization Recommendations</h4>
        <Tag type="green" size="md">
          Potential savings: {formatCurrency(totalSavings)}/mo
        </Tag>
      </div>

      {recommendations.map((rec) => {
        const priority = priorityConfig[rec.priority] ?? priorityConfig.medium!;

        return (
          <Tile key={rec.id} style={{ marginBottom: "0.5rem" }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "flex-start",
                marginBottom: "0.5rem",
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
                  <p style={{ fontWeight: 600 }}>{rec.title}</p>
                  <Tag type={priority.color} size="sm">
                    {priority.label}
                  </Tag>
                </div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                  {rec.description}
                </p>
              </div>
              <div style={{ textAlign: "right", minWidth: "120px", marginLeft: "1rem" }}>
                <p style={{ fontWeight: 600, color: "var(--cds-support-success)" }}>
                  Save {formatCurrency(rec.estimated_savings_monthly)}/mo
                </p>
              </div>
            </div>

            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginTop: "0.5rem",
              }}
            >
              <Tag type="gray" size="sm">
                {rec.category}
              </Tag>
              <Button kind="tertiary" size="sm">
                {rec.action_label}
              </Button>
            </div>
          </Tile>
        );
      })}
    </div>
  );
}
