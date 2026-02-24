import { useState } from "react";
import {
  Button,
  Tabs,
  TabList,
  Tab,
  TabPanels,
  TabPanel,
  Select,
  SelectItem,
  Tag,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableContainer,
  InlineLoading,
  InlineNotification,
} from "@carbon/react";
import { Play, StopOutline, Checkmark } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { RecoveryProgress } from "../components/recovery/RecoveryProgress";
import { useApplications } from "../hooks/useApplications";
import {
  useInitiateRecovery,
  useRecoveryEvents,
  useRecoveryStatus,
  useConfirmStep,
  useCancelRecovery,
} from "../hooks/useRecovery";
import type { RecoveryStatus } from "../types";

const STATUS_TAG: Record<string, { type: "green" | "red" | "blue" | "gray"; label: string }> = {
  completed: { type: "green", label: "Completed" },
  failed: { type: "red", label: "Failed" },
  running: { type: "blue", label: "Running" },
  pending: { type: "gray", label: "Pending" },
};

function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString();
}

export default function RecoverPage() {
  const [selectedAppId, setSelectedAppId] = useState("");
  const [activeEventId, setActiveEventId] = useState<string | null>(null);

  const { data: appsData } = useApplications(1, 100);
  const { data: eventsData, isLoading: eventsLoading } = useRecoveryEvents();
  const { data: activeEvent } = useRecoveryStatus(activeEventId);
  const initiateMutation = useInitiateRecovery();
  const confirmMutation = useConfirmStep();
  const cancelMutation = useCancelRecovery();

  const apps = appsData?.items ?? [];
  const events = eventsData?.items ?? [];

  const selectedApp = apps.find((a) => a.id === selectedAppId);

  const handleInitiate = () => {
    if (!selectedApp) return;
    initiateMutation.mutate(
      {
        application_id: selectedApp.id,
        event_type: "failover",
        target_region: selectedApp.target_region,
      },
      {
        onSuccess: (data) => setActiveEventId(data.id),
      },
    );
  };

  const isRunning =
    activeEvent?.status === "running" || activeEvent?.status === "pending";
  const isAtGate =
    isRunning && activeEvent?.narrative?.includes("awaiting confirmation");

  const historyHeaders = [
    { key: "app_name", header: "Application" },
    { key: "event_type", header: "Type" },
    { key: "status", header: "Status" },
    { key: "progress_pct", header: "Progress" },
    { key: "created_at", header: "Date" },
  ];

  const historyRows = events.map((e) => ({
    id: e.id,
    app_name: apps.find((a) => a.id === e.application_id)?.name ?? e.application_id,
    event_type: e.event_type,
    status: e.status,
    progress_pct: `${e.progress_pct}%`,
    created_at: formatDate(e.created_at),
  }));

  return (
    <>
      <PageHeader title="Recovery" subtitle="Failover and failback operations" />

      <Tabs>
        <TabList aria-label="Recovery tabs">
          <Tab>Active Recovery</Tab>
          <Tab>History</Tab>
        </TabList>
        <TabPanels>
          {/* Active Recovery Tab */}
          <TabPanel>
            <div style={{ maxWidth: 600, marginTop: "1rem" }}>
              <Select
                id="app-select"
                labelText="Application"
                value={selectedAppId}
                onChange={(e: React.ChangeEvent<HTMLSelectElement>) =>
                  setSelectedAppId(e.target.value)
                }
              >
                <SelectItem value="" text="Select an application..." />
                {apps.map((app) => (
                  <SelectItem key={app.id} value={app.id} text={app.name} />
                ))}
              </Select>

              <div style={{ marginTop: "1rem", display: "flex", gap: "0.5rem" }}>
                <Button
                  renderIcon={Play}
                  onClick={handleInitiate}
                  disabled={!selectedAppId || isRunning || initiateMutation.isPending}
                >
                  {initiateMutation.isPending ? "Initiating..." : "Initiate Recovery"}
                </Button>
              </div>

              {initiateMutation.isError && (
                <InlineNotification
                  kind="error"
                  title="Error"
                  subtitle="Failed to initiate recovery"
                  lowContrast
                  style={{ marginTop: "1rem" }}
                />
              )}

              {activeEvent && (
                <div
                  style={{
                    marginTop: "1.5rem",
                    padding: "1rem",
                    background: "var(--cds-layer-01)",
                    borderRadius: "4px",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: "1rem",
                    }}
                  >
                    <h4>Recovery Progress</h4>
                    <Tag
                      type={STATUS_TAG[activeEvent.status]?.type ?? "gray"}
                      size="md"
                    >
                      {STATUS_TAG[activeEvent.status]?.label ?? activeEvent.status}
                    </Tag>
                  </div>

                  <RecoveryProgress event={activeEvent} />

                  <p
                    style={{
                      color: "var(--cds-text-secondary)",
                      fontSize: "0.875rem",
                      marginTop: "0.75rem",
                    }}
                  >
                    {activeEvent.narrative}
                  </p>

                  {activeEvent.error_message && (
                    <InlineNotification
                      kind="error"
                      title="Error"
                      subtitle={activeEvent.error_message}
                      lowContrast
                      style={{ marginTop: "0.5rem" }}
                    />
                  )}

                  {isRunning && (
                    <div style={{ marginTop: "1rem", display: "flex", gap: "0.5rem" }}>
                      {isAtGate && (
                        <Button
                          kind="primary"
                          size="sm"
                          renderIcon={Checkmark}
                          onClick={() => confirmMutation.mutate(activeEvent.id)}
                          disabled={confirmMutation.isPending}
                        >
                          Confirm DNS Cutover
                        </Button>
                      )}
                      <Button
                        kind="danger--ghost"
                        size="sm"
                        renderIcon={StopOutline}
                        onClick={() => cancelMutation.mutate(activeEvent.id)}
                        disabled={cancelMutation.isPending}
                      >
                        Cancel Recovery
                      </Button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </TabPanel>

          {/* History Tab */}
          <TabPanel>
            {eventsLoading && <InlineLoading description="Loading history..." />}

            {!eventsLoading && events.length === 0 && (
              <EmptyState
                title="No recovery events"
                description="Recovery operations will appear here when initiated."
              />
            )}

            {events.length > 0 && (
              <DataTable rows={historyRows} headers={historyHeaders}>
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
                            (header: { key: string; header: string }) => (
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
                          }) => (
                            <TableRow key={row.id} {...getRowProps({ row })}>
                              {row.cells.map((cell) =>
                                cell.info.header === "Status" ? (
                                  <TableCell key={cell.id}>
                                    <Tag
                                      type={
                                        STATUS_TAG[cell.value as RecoveryStatus]?.type ?? "gray"
                                      }
                                      size="sm"
                                    >
                                      {STATUS_TAG[cell.value as RecoveryStatus]?.label ??
                                        cell.value}
                                    </Tag>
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
          </TabPanel>
        </TabPanels>
      </Tabs>
    </>
  );
}
