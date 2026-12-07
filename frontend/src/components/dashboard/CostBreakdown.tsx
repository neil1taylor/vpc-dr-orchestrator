import { Tile, Tag } from "@carbon/react";
import { useCostSummary, useApplicationCost } from "../../hooks/useDashboard";
import { formatCurrency } from "../../utils/formatters";
import type { CostLineItem } from "../../types";

interface CostBreakdownProps {
  applicationId?: string;
}

interface CategoryItem {
  key: string;
  label: string;
  amount: number;
}

function extractCategories(breakdown: Record<string, CostLineItem | undefined>): CategoryItem[] {
  const categoryLabels: Record<string, string> = {
    snapshot_storage: "Snapshot Storage",
    cross_region_transfer: "Cross-Region Transfer",
    standby_infrastructure: "Standby Infrastructure",
    standby_volumes: "Standby Volumes",
    agent_vsis: "Agent VSIs",
  };

  return Object.entries(breakdown)
    .filter(([, item]) => item != null)
    .map(([key, item]) => ({
      key,
      label: categoryLabels[key] ?? item!.description,
      amount: item!.monthly,
    }));
}

const categoryColors = [
  "var(--cds-interactive)",
  "var(--cds-support-info)",
  "var(--cds-support-success)",
  "var(--cds-support-warning)",
  "var(--cds-support-error)",
];

export function CostBreakdown({ applicationId }: CostBreakdownProps) {
  const costSummaryQuery = useCostSummary();
  const appCostQuery = useApplicationCost(applicationId ?? null);

  const isLoading = applicationId ? appCostQuery.isLoading : costSummaryQuery.isLoading;

  if (isLoading) return null;

  // Build a unified view
  let totalMonthly = 0;
  let categories: CategoryItem[] = [];

  if (applicationId && appCostQuery.data) {
    const cost = appCostQuery.data;
    totalMonthly = cost.total_monthly;
    categories = extractCategories(cost.breakdown as Record<string, CostLineItem | undefined>);
  } else if (!applicationId && costSummaryQuery.data) {
    const summary = costSummaryQuery.data;
    totalMonthly = summary.total_monthly;

    // Aggregate categories across all applications
    const catMap: Record<string, number> = {};
    for (const appCost of summary.application_costs) {
      for (const [key, item] of Object.entries(appCost.breakdown)) {
        if (item) {
          catMap[key] = (catMap[key] ?? 0) + item.monthly;
        }
      }
    }

    const categoryLabels: Record<string, string> = {
      snapshot_storage: "Snapshot Storage",
      cross_region_transfer: "Cross-Region Transfer",
      standby_infrastructure: "Standby Infrastructure",
      standby_volumes: "Standby Volumes",
      agent_vsis: "Agent VSIs",
    };

    categories = Object.entries(catMap).map(([key, amount]) => ({
      key,
      label: categoryLabels[key] ?? key,
      amount,
    }));
  }

  if (categories.length === 0) return null;

  // Sort by amount descending
  categories.sort((a, b) => b.amount - a.amount);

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
        <h4>Cost Breakdown</h4>
        <span style={{ fontSize: "1.25rem", fontWeight: 600 }}>
          {formatCurrency(totalMonthly)}/mo
        </span>
      </div>

      <Tile>
        {/* Stacked bar */}
        {totalMonthly > 0 && (
          <div
            style={{
              display: "flex",
              height: "12px",
              borderRadius: "6px",
              overflow: "hidden",
              marginBottom: "1rem",
            }}
          >
            {categories.map((cat, idx) => {
              const pct = (cat.amount / totalMonthly) * 100;
              return (
                <div
                  key={cat.key}
                  style={{
                    width: `${pct}%`,
                    background: categoryColors[idx % categoryColors.length],
                    minWidth: pct > 0 ? "2px" : "0",
                  }}
                  title={`${cat.label}: ${formatCurrency(cat.amount)}`}
                />
              );
            })}
          </div>
        )}

        {/* Category list */}
        {categories.map((cat, idx) => {
          const pct = totalMonthly > 0 ? ((cat.amount / totalMonthly) * 100).toFixed(1) : "0";
          return (
            <div
              key={cat.key}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                padding: "0.5rem 0",
                borderBottom:
                  idx < categories.length - 1 ? "1px solid var(--cds-border-subtle)" : "none",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <div
                  style={{
                    width: "12px",
                    height: "12px",
                    borderRadius: "2px",
                    background: categoryColors[idx % categoryColors.length],
                    flexShrink: 0,
                  }}
                />
                <span>{cat.label}</span>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                <span style={{ fontWeight: 600 }}>{formatCurrency(cat.amount)}</span>
                <Tag type="gray" size="sm">
                  {pct}%
                </Tag>
              </div>
            </div>
          );
        })}
      </Tile>
    </div>
  );
}
