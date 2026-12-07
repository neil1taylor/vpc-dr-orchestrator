import { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import {
  Tabs,
  TabList,
  Tab,
  TabPanels,
  TabPanel,
  Tag,
  Button,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableContainer,
  InlineLoading,
  Modal,
  Tile,
} from "@carbon/react";
import { TrashCan, ArrowRight, ArrowLeft } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { ConfidenceScore } from "../components/common/ConfidenceScore";
import { StatusIndicator } from "../components/common/StatusIndicator";
import { DiscoveryPanel } from "../components/discovery/DiscoveryPanel";
import { TopologyDiagram } from "../components/applications/TopologyDiagram";
import { DriftStatus } from "../components/applications/DriftStatus";
import { CriticalTierSetup } from "../components/applications/CriticalTierSetup";
import { K8sClusterProtection } from "../components/applications/K8sClusterProtection";
import { useApplication } from "../hooks/useApplications";
import { useResources, useAssignResources, useUnassignResource } from "../hooks/useResources";
import {
  useAppReplicationStatus,
  useCreateSchedule,
  useTakeSnapshot,
} from "../hooks/useReplication";
import { useApplicationCost } from "../hooks/useDashboard";
import { DR_TIERS, REGIONS } from "../utils/constants";
import { formatCurrency } from "../utils/formatters";
import type { Resource } from "../types";

function regionLabel(name: string): string {
  return REGIONS.find((r) => r.name === name)?.displayName ?? name;
}

const RESOURCE_TYPE_LABELS: Record<string, string> = {
  vpc: "VPC",
  vsi: "Virtual Server",
  subnet: "Subnet",
  volume: "Block Volume",
  security_group: "Security Group",
};

export default function ApplicationDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [discoveryOpen, setDiscoveryOpen] = useState(false);

  const { data: app, isLoading } = useApplication(id!);
  const { data: resourcesData } = useResources(app ? { application_id: id, page_size: 100 } : {});
  const assignResources = useAssignResources();
  const unassignResource = useUnassignResource();
  const { data: replStatus } = useAppReplicationStatus(id ?? null);
  const createSchedule = useCreateSchedule();
  const takeSnapshot = useTakeSnapshot();
  const { data: costEstimate } = useApplicationCost(id ?? null);

  if (isLoading) {
    return <InlineLoading description="Loading application..." />;
  }

  if (!app) {
    return (
      <PageHeader
        title="Application Not Found"
        actions={
          <Button kind="ghost" onClick={() => navigate("/applications")}>
            Back to Applications
          </Button>
        }
      />
    );
  }

  const tierInfo = DR_TIERS[app.tier];
  const resources = resourcesData?.items ?? [];

  const resourceHeaders = [
    { key: "name", header: "Name" },
    { key: "resource_type", header: "Type" },
    { key: "region", header: "Region" },
    { key: "status", header: "Status" },
    { key: "actions", header: "" },
  ];

  const resourceRows = resources.map((r) => ({
    id: r.id,
    name: r.name,
    resource_type: RESOURCE_TYPE_LABELS[r.resource_type] ?? r.resource_type,
    region: regionLabel(r.region),
    status: r.status,
    actions: "",
  }));

  const handleAssign = (selected: Resource[]) => {
    assignResources.mutate(
      { appId: id!, resourceIds: selected.map((r) => r.id) },
      { onSuccess: () => setDiscoveryOpen(false) },
    );
  };

  return (
    <>
      <PageHeader
        title={app.name}
        subtitle={app.description || undefined}
        actions={
          <Button kind="ghost" renderIcon={ArrowLeft} onClick={() => navigate("/applications")}>
            Back
          </Button>
        }
      />

      <Tabs>
        <TabList aria-label="Application tabs">
          <Tab>Overview</Tab>
          <Tab>Resources ({resources.length})</Tab>
          <Tab>Replication</Tab>
          <Tab>Topology</Tab>
          {(app.tier === "critical" || app.tier === "always_on") && <Tab>Standby</Tab>}
          <Tab>Kubernetes</Tab>
        </TabList>
        <TabPanels>
          {/* Overview Tab */}
          <TabPanel>
            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(250px, 1fr))",
                gap: "1.5rem",
                marginTop: "1rem",
              }}
            >
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Status</p>
                <StatusIndicator status={app.status} />
              </div>
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>DR Tier</p>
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
                  size="md"
                >
                  {tierInfo.label} (RPO: {tierInfo.rpo}, RTO: {tierInfo.rto})
                </Tag>
              </div>
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                  Recovery Path
                </p>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <span>{regionLabel(app.source_region)}</span>
                  <ArrowRight size={16} />
                  <span>{regionLabel(app.target_region)}</span>
                </div>
              </div>
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                  Confidence Score
                </p>
                <ConfidenceScore score={app.confidence_score} />
              </div>
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Resources</p>
                <span style={{ fontSize: "1.5rem", fontWeight: 600 }}>{resources.length}</span>
              </div>
              <div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>Drift</p>
                <DriftStatus applicationId={id!} />
              </div>
            </div>

            {/* Cost section */}
            {costEstimate && (
              <div style={{ marginTop: "2rem" }}>
                <h4 style={{ marginBottom: "0.5rem" }}>Estimated DR Cost</h4>
                <Tile>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: "0.5rem",
                    }}
                  >
                    <span style={{ color: "var(--cds-text-secondary)" }}>Monthly estimate</span>
                    <span style={{ fontSize: "1.25rem", fontWeight: 600 }}>
                      {formatCurrency(costEstimate.total_monthly)}
                    </span>
                  </div>
                  {Object.values(costEstimate.breakdown)
                    .filter(Boolean)
                    .map((item, i) => (
                      <div
                        key={i}
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          fontSize: "0.875rem",
                          color: "var(--cds-text-secondary)",
                          marginTop: "0.25rem",
                        }}
                      >
                        <span>{item!.description}</span>
                        <span>{formatCurrency(item!.monthly)}</span>
                      </div>
                    ))}
                </Tile>
              </div>
            )}
          </TabPanel>

          {/* Resources Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <div style={{ display: "flex", justifyContent: "flex-end", marginBottom: "1rem" }}>
                <Button size="sm" onClick={() => setDiscoveryOpen(true)}>
                  Add Resources
                </Button>
              </div>

              {resources.length === 0 ? (
                <p style={{ color: "var(--cds-text-secondary)" }}>
                  No resources assigned. Use "Add Resources" to discover and assign VPC resources.
                </p>
              ) : (
                <DataTable rows={resourceRows} headers={resourceHeaders}>
                  {({
                    rows: tableRows,
                    headers: tableHeaders,
                    getHeaderProps,
                    getRowProps,
                    getTableContainerProps,
                  }: // eslint-disable-next-line @typescript-eslint/no-explicit-any
                  any) => (
                    <TableContainer {...getTableContainerProps()}>
                      <Table>
                        <TableHead>
                          <TableRow>
                            {tableHeaders.map(
                              (header: {
                                key: string;
                                header: string;
                                getHeaderProps: () => object;
                              }) => (
                                <TableHeader key={header.key} {...getHeaderProps({ header })}>
                                  {header.header}
                                </TableHeader>
                              ),
                            )}
                          </TableRow>
                        </TableHead>
                        <TableBody>
                          {tableRows.map(
                            (row: {
                              id: string;
                              cells: { id: string; info: { header: string }; value: string }[];
                              getRowProps: () => object;
                            }) => (
                              <TableRow key={row.id} {...getRowProps({ row })}>
                                {row.cells.map((cell) =>
                                  cell.info.header === "" ? (
                                    <TableCell key={cell.id}>
                                      <Button
                                        kind="ghost"
                                        size="sm"
                                        hasIconOnly
                                        renderIcon={TrashCan}
                                        iconDescription="Remove"
                                        onClick={() =>
                                          unassignResource.mutate({
                                            appId: id!,
                                            resourceId: row.id,
                                          })
                                        }
                                      />
                                    </TableCell>
                                  ) : (
                                    <TableCell key={cell.id}>{cell.value}</TableCell>
                                  ),
                                )}
                              </TableRow>
                            ),
                          )}
                        </TableBody>
                      </Table>
                    </TableContainer>
                  )}
                </DataTable>
              )}
            </div>
          </TabPanel>

          {/* Replication Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              {!replStatus || replStatus.status === "unprotected" ? (
                <div>
                  <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
                    This application does not have replication protection enabled.
                  </p>
                  <Button
                    onClick={() => createSchedule.mutate(id!)}
                    disabled={createSchedule.isPending}
                  >
                    {createSchedule.isPending ? "Enabling..." : "Enable Protection"}
                  </Button>
                </div>
              ) : (
                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fit, minmax(200px, 1fr))",
                    gap: "1rem",
                  }}
                >
                  <Tile>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      Status
                    </p>
                    <Tag
                      type={
                        replStatus.status === "protected"
                          ? "green"
                          : replStatus.status === "at_risk"
                            ? "red"
                            : "gray"
                      }
                      size="md"
                      style={{ marginTop: "0.25rem" }}
                    >
                      {replStatus.status}
                    </Tag>
                  </Tile>
                  <Tile>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      RPO Target
                    </p>
                    <h3 style={{ marginTop: "0.25rem" }}>{replStatus.rpo_target_hours}h</h3>
                  </Tile>
                  <Tile>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      RPO Actual
                    </p>
                    <h3 style={{ marginTop: "0.25rem" }}>
                      {replStatus.rpo_actual_hours != null
                        ? `${replStatus.rpo_actual_hours}h`
                        : "—"}
                    </h3>
                  </Tile>
                  <Tile>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      Last Snapshot
                    </p>
                    <p style={{ marginTop: "0.25rem", fontSize: "0.875rem" }}>
                      {replStatus.last_snapshot_at
                        ? new Date(replStatus.last_snapshot_at).toLocaleString()
                        : "Never"}
                    </p>
                  </Tile>
                  <Tile>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                      Next Snapshot
                    </p>
                    <p style={{ marginTop: "0.25rem", fontSize: "0.875rem" }}>
                      {replStatus.next_snapshot_at
                        ? new Date(replStatus.next_snapshot_at).toLocaleString()
                        : "—"}
                    </p>
                  </Tile>
                  <Tile>
                    <Button
                      size="sm"
                      onClick={() => takeSnapshot.mutate(id!)}
                      disabled={takeSnapshot.isPending}
                      style={{ marginTop: "0.5rem" }}
                    >
                      {takeSnapshot.isPending ? "Taking..." : "Take Snapshot Now"}
                    </Button>
                  </Tile>
                </div>
              )}
            </div>
          </TabPanel>

          {/* Topology Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <TopologyDiagram
                resources={resources}
                sourceRegion={app.source_region}
                targetRegion={app.target_region}
              />
            </div>
          </TabPanel>

          {/* Standby Tab (Critical/Always On tiers only) */}
          {(app.tier === "critical" || app.tier === "always_on") && (
            <TabPanel>
              <div style={{ marginTop: "1rem" }}>
                <CriticalTierSetup applicationId={id!} tier={app.tier} />
              </div>
            </TabPanel>
          )}

          {/* Kubernetes Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <K8sClusterProtection applicationId={id!} />
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>

      {/* Discovery Modal */}
      <Modal
        open={discoveryOpen}
        onRequestClose={() => setDiscoveryOpen(false)}
        modalHeading="Discover & Assign Resources"
        passiveModal
        size="lg"
      >
        <DiscoveryPanel applicationId={id} onAssign={handleAssign} />
      </Modal>
    </>
  );
}
