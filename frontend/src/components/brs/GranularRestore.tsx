import { useState } from "react";
import {
  Button,
  DataTable,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeader,
  TableRow,
  TableSelectRow,
  TableSelectAll,
  TableToolbar,
  TableToolbarContent,
  Modal,
  Stack,
  TextInput,
  InlineNotification,
} from "@carbon/react";
import apiClient from "../../api/client";

interface BRSBackupRow {
  id: string;
  backup_id: string;
  status: string;
  size_gb: number;
  started_at: string | null;
  completed_at: string | null;
  retention_days: number;
}

interface GranularRestoreProps {
  backups: BRSBackupRow[];
  applicationName: string;
  onRestoreInitiated?: (backupId: string) => void;
}

const HEADERS = [
  { key: "backup_id", header: "Backup ID" },
  { key: "status", header: "Status" },
  { key: "size_gb", header: "Size (GB)" },
  { key: "completed_at", header: "Completed" },
  { key: "retention_days", header: "Retention (days)" },
];

export function GranularRestore({
  backups,
  applicationName,
  onRestoreInitiated,
}: GranularRestoreProps) {
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [selectedBackupId, setSelectedBackupId] = useState<string | null>(null);
  const [targetVsi, setTargetVsi] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const rows = backups.map((b) => ({
    ...b,
    completed_at: b.completed_at
      ? new Date(b.completed_at).toLocaleString()
      : "In progress",
  }));

  const handleRestore = async () => {
    if (!selectedBackupId) return;
    setSubmitting(true);
    setError(null);

    try {
      await apiClient.post("/brs/restore", {
        backup_id: selectedBackupId,
        target_config: { vsi_id: targetVsi },
      });
      onRestoreInitiated?.(selectedBackupId);
      setConfirmOpen(false);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to initiate restore"
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <DataTable rows={rows} headers={HEADERS} radio>
        {({
          rows: tableRows,
          headers,
          getHeaderProps,
          getRowProps,
          getSelectionProps,
          getTableContainerProps,
        }) => (
          <TableContainer
            title="Granular Restore"
            description={`Select a backup to restore for ${applicationName}`}
            {...getTableContainerProps()}
          >
            <TableToolbar>
              <TableToolbarContent>
                <Button
                  kind="primary"
                  disabled={!selectedBackupId}
                  onClick={() => setConfirmOpen(true)}
                >
                  Restore Selected
                </Button>
              </TableToolbarContent>
            </TableToolbar>
            <Table>
              <TableHead>
                <TableRow>
                  <TableSelectAll {...getSelectionProps()} />
                  {headers.map((header) => (
                    <TableHeader
                      key={header.key}
                      {...getHeaderProps({ header })}
                    >
                      {header.header}
                    </TableHeader>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                {tableRows.map((row) => (
                  <TableRow key={row.id} {...getRowProps({ row })}>
                    <TableSelectRow
                      {...getSelectionProps({ row })}
                      onChange={() => setSelectedBackupId(row.id)}
                    />
                    {row.cells.map((cell) => (
                      <TableCell key={cell.id}>{cell.value}</TableCell>
                    ))}
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </DataTable>

      <Modal
        open={confirmOpen}
        modalHeading="Confirm Granular Restore"
        primaryButtonText={submitting ? "Restoring..." : "Restore"}
        secondaryButtonText="Cancel"
        primaryButtonDisabled={submitting || !targetVsi}
        onRequestSubmit={handleRestore}
        onRequestClose={() => setConfirmOpen(false)}
      >
        <Stack gap={5}>
          <p>
            You are about to restore from backup <strong>{selectedBackupId}</strong>{" "}
            for <strong>{applicationName}</strong>.
          </p>

          <TextInput
            id="target-vsi"
            labelText="Target VSI ID"
            placeholder="Enter the target VSI ID for restore"
            value={targetVsi}
            onChange={(e) => setTargetVsi(e.target.value)}
          />

          {error && (
            <InlineNotification
              kind="error"
              title="Restore failed"
              subtitle={error}
              lowContrast
            />
          )}
        </Stack>
      </Modal>
    </>
  );
}
