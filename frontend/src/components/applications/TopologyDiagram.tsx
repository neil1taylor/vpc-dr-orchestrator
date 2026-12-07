import { Tile, Tag } from "@carbon/react";
import { ArrowRight } from "@carbon/icons-react";
import type { Resource } from "../../types";

interface TopologyDiagramProps {
  resources: Resource[];
  sourceRegion: string;
  targetRegion: string;
}

const RESOURCE_ICONS: Record<string, string> = {
  vpc: "VPC",
  vsi: "VSI",
  subnet: "Subnet",
  volume: "Vol",
  security_group: "SG",
};

const RESOURCE_COLORS: Record<string, string> = {
  vpc: "blue",
  vsi: "teal",
  subnet: "cyan",
  volume: "purple",
  security_group: "gray",
};

export function TopologyDiagram({ resources, sourceRegion, targetRegion }: TopologyDiagramProps) {
  if (resources.length === 0) {
    return <p style={{ color: "var(--cds-text-secondary)" }}>No resources to display.</p>;
  }

  // Group resources by type
  const grouped: Record<string, Resource[]> = {};
  for (const r of resources) {
    const type = r.resource_type;
    if (!grouped[type]) grouped[type] = [];
    grouped[type].push(r);
  }

  const typeOrder = ["vpc", "subnet", "security_group", "vsi", "volume"];
  const sortedTypes = typeOrder.filter((t) => grouped[t]);

  return (
    <div style={{ display: "flex", gap: "2rem", alignItems: "flex-start" }}>
      {/* Source side */}
      <div style={{ flex: 1 }}>
        <div style={{ textAlign: "center", marginBottom: "1rem" }}>
          <Tag type="blue" size="md">
            {sourceRegion} (Source)
          </Tag>
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))",
            gap: "0.5rem",
          }}
        >
          {sortedTypes.map((type) =>
            (grouped[type] ?? []).map((r) => (
              <Tile key={r.id} style={{ padding: "0.5rem", fontSize: "0.75rem" }}>
                <Tag
                  type={RESOURCE_COLORS[type] as "blue" | "teal" | "cyan" | "purple" | "gray"}
                  size="sm"
                  style={{ marginBottom: "0.25rem" }}
                >
                  {RESOURCE_ICONS[type] ?? type}
                </Tag>
                <p style={{ fontWeight: 500, wordBreak: "break-word" }}>{r.name}</p>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.625rem" }}>
                  {r.status}
                </p>
              </Tile>
            )),
          )}
        </div>
      </div>

      {/* Arrow */}
      <div style={{ display: "flex", alignItems: "center", paddingTop: "3rem" }}>
        <ArrowRight size={32} />
      </div>

      {/* Target side */}
      <div style={{ flex: 1 }}>
        <div style={{ textAlign: "center", marginBottom: "1rem" }}>
          <Tag type="green" size="md">
            {targetRegion} (Target)
          </Tag>
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))",
            gap: "0.5rem",
          }}
        >
          {sortedTypes.map((type) =>
            (grouped[type] ?? []).map((r) => (
              <Tile
                key={`target-${r.id}`}
                style={{
                  padding: "0.5rem",
                  fontSize: "0.75rem",
                  opacity: 0.6,
                  borderStyle: "dashed",
                }}
              >
                <Tag
                  type={RESOURCE_COLORS[type] as "blue" | "teal" | "cyan" | "purple" | "gray"}
                  size="sm"
                  style={{ marginBottom: "0.25rem" }}
                >
                  {RESOURCE_ICONS[type] ?? type}
                </Tag>
                <p style={{ fontWeight: 500, wordBreak: "break-word" }}>{r.name}-dr</p>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.625rem" }}>
                  pending clone
                </p>
              </Tile>
            )),
          )}
        </div>
      </div>
    </div>
  );
}
