import { Grid, Column, Tile, Tag } from "@carbon/react";
import { useCostSummary } from "../../hooks/useDashboard";
import { formatCurrency } from "../../utils/formatters";
import { DR_TIERS } from "../../utils/constants";
import type { DRTier } from "../../types";

export function CostSummary() {
  const { data: costData, isLoading } = useCostSummary();

  if (isLoading || !costData) return null;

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
        <h4>DR Cost Estimate</h4>
        <span style={{ fontSize: "1.25rem", fontWeight: 600 }}>
          {formatCurrency(costData.total_monthly)}/mo
        </span>
      </div>
      <Grid narrow>
        {costData.application_costs.map((cost) => {
          const tier = DR_TIERS[cost.tier as DRTier];
          const items = Object.values(cost.breakdown).filter(Boolean);

          return (
            <Column key={cost.application_id} lg={8} md={8} sm={4}>
              <Tile style={{ marginBottom: "0.5rem" }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    marginBottom: "0.5rem",
                  }}
                >
                  <div>
                    <p style={{ fontWeight: 600 }}>{cost.application_name}</p>
                    <Tag type="gray" size="sm" style={{ marginTop: "0.25rem" }}>
                      {tier?.label ?? cost.tier}
                    </Tag>
                  </div>
                  <span style={{ fontWeight: 600 }}>{formatCurrency(cost.total_monthly)}/mo</span>
                </div>
                {items.map((item, i) => (
                  <div
                    key={i}
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      fontSize: "0.75rem",
                      color: "var(--cds-text-secondary)",
                      marginTop: "0.25rem",
                    }}
                  >
                    <span>{item!.description}</span>
                    <span>{formatCurrency(item!.monthly)}</span>
                  </div>
                ))}
              </Tile>
            </Column>
          );
        })}
      </Grid>
    </div>
  );
}
