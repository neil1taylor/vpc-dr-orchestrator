import { useState } from "react";
import {
  Tile,
  Button,
  Tag,
  InlineLoading,
  Modal,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
} from "@carbon/react";
import { Search, Renew } from "@carbon/icons-react";
import {
  useK8sClusters,
  useDiscoverK8sClusters,
  useBackupK8sCluster,
  useK8sBackups,
} from "../../hooks/useK8s";
import { formatDate } from "../../utils/formatters";

interface K8sClusterProtectionProps {
  applicationId: string;
}

const backupStatusConfig: Record<
  string,
  { color: "green" | "blue" | "red" | "gray"; label: string }
> = {
  protected: { color: "green", label: "Protected" },
  unprotected: { color: "red", label: "Unprotected" },
  in_progress: { color: "blue", label: "Backing Up" },
};

export function K8sClusterProtection({ applicationId }: K8sClusterProtectionProps) {
  const [showBackupHistory, setShowBackupHistory] = useState(false);

  const { data: clusters, isLoading: clustersLoading } = useK8sClusters(applicationId);
  const { data: backups, isLoading: backupsLoading } = useK8sBackups(applicationId);
  const discoverMutation = useDiscoverK8sClusters();
  const backupMutation = useBackupK8sCluster();

  const handleDiscover = () => {
    discoverMutation.mutate(applicationId);
  };

  const handleBackup = (clusterId: string) => {
    backupMutation.mutate({ applicationId, clusterId });
  };

  if (clustersLoading) {
    return (
      <Tile>
        <InlineLoading description="Loading Kubernetes clusters..." />
      </Tile>
    );
  }

  const backupRows = (backups ?? []).map((b) => ({
    id: b.id,
    cluster: b.cluster_name,
    status: b.status,
    started: b.started_at ? formatDate(b.started_at) : "-",
    completed: b.completed_at ? formatDate(b.completed_at) : "-",
    size: `${b.size_gb.toFixed(1)} GB`,
    namespaces: b.namespaces.join(", ") || "All",
  }));

  const backupHeaders = [
    { key: "cluster", header: "Cluster" },
    { key: "status", header: "Status" },
    { key: "started", header: "Started" },
    { key: "completed", header: "Completed" },
    { key: "size", header: "Size" },
    { key: "namespaces", header: "Namespaces" },
  ];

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
        <h4>Kubernetes Cluster Protection</h4>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <Button
            kind="tertiary"
            size="sm"
            onClick={() => setShowBackupHistory(true)}
            disabled={!backups || backups.length === 0}
          >
            Backup History
          </Button>
          <Button
            kind="primary"
            size="sm"
            renderIcon={Search}
            onClick={handleDiscover}
            disabled={discoverMutation.isPending}
          >
            {discoverMutation.isPending ? "Discovering..." : "Discover Clusters"}
          </Button>
        </div>
      </div>

      {discoverMutation.isPending && (
        <Tile style={{ marginBottom: "0.5rem" }}>
          <InlineLoading description="Scanning for IKS/ROKS clusters in the VPC..." />
        </Tile>
      )}

      {(!clusters || clusters.length === 0) && !discoverMutation.isPending && (
        <Tile>
          <p style={{ color: "var(--cds-text-secondary)" }}>
            No Kubernetes clusters found for this application. Click "Discover Clusters" to scan for
            IKS and ROKS clusters in the associated VPC.
          </p>
        </Tile>
      )}

      {clusters && clusters.length > 0 && (
        <div>
          {clusters.map((cluster) => {
            const bsConfig =
              backupStatusConfig[cluster.backup_status] ?? backupStatusConfig.unprotected!;
            const isBackingUp =
              backupMutation.isPending && backupMutation.variables?.clusterId === cluster.id;

            return (
              <Tile key={cluster.id} style={{ marginBottom: "0.5rem" }}>
                <div
                  style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
                >
                  <div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                        marginBottom: "0.25rem",
                      }}
                    >
                      <p style={{ fontWeight: 600 }}>{cluster.name}</p>
                      <Tag type="gray" size="sm">
                        {cluster.cluster_type.toUpperCase()}
                      </Tag>
                      <Tag type={bsConfig.color} size="sm">
                        {bsConfig.label}
                      </Tag>
                    </div>
                    <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                      {cluster.region} | {cluster.worker_count} workers | Status: {cluster.status}
                    </p>
                    {cluster.last_backup_at && (
                      <p
                        style={{
                          fontSize: "0.75rem",
                          color: "var(--cds-text-secondary)",
                          marginTop: "0.25rem",
                        }}
                      >
                        Last backup: {formatDate(cluster.last_backup_at)}
                      </p>
                    )}
                  </div>
                  <Button
                    kind="ghost"
                    size="sm"
                    renderIcon={Renew}
                    onClick={() => handleBackup(cluster.id)}
                    disabled={isBackingUp || cluster.backup_status === "in_progress"}
                  >
                    {isBackingUp ? "Starting..." : "Backup Now"}
                  </Button>
                </div>
              </Tile>
            );
          })}
        </div>
      )}

      {/* Backup History Modal */}
      <Modal
        open={showBackupHistory}
        onRequestClose={() => setShowBackupHistory(false)}
        modalHeading="Kubernetes Backup History"
        passiveModal
        size="lg"
      >
        {backupsLoading && <InlineLoading description="Loading backup history..." />}

        {backupRows.length === 0 && !backupsLoading && (
          <p style={{ color: "var(--cds-text-secondary)" }}>No backup records found.</p>
        )}

        {backupRows.length > 0 && (
          <DataTable rows={backupRows} headers={backupHeaders}>
            {({ rows, headers, getHeaderProps, getRowProps, getTableProps }) => (
              <Table {...getTableProps()} size="sm">
                <TableHead>
                  <TableRow>
                    {headers.map((header) => {
                      const { key, ...headerProps } = getHeaderProps({ header });
                      return (
                        <TableHeader key={key} {...headerProps}>
                          {header.header}
                        </TableHeader>
                      );
                    })}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {rows.map((row) => {
                    const { key, ...rowProps } = getRowProps({ row });
                    return (
                      <TableRow key={key} {...rowProps}>
                        {row.cells.map((cell) => (
                          <TableCell key={cell.id}>
                            {cell.info.header === "status" ? (
                              <Tag
                                type={
                                  cell.value === "completed"
                                    ? "green"
                                    : cell.value === "failed"
                                      ? "red"
                                      : "blue"
                                }
                                size="sm"
                              >
                                {cell.value}
                              </Tag>
                            ) : (
                              cell.value
                            )}
                          </TableCell>
                        ))}
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
            )}
          </DataTable>
        )}
      </Modal>
    </div>
  );
}
