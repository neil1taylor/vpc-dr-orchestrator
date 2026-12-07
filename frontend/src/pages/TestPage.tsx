import { useState } from "react";
import {
  Button,
  Tile,
  Tag,
  InlineLoading,
  InlineNotification,
  Tabs,
  TabList,
  Tab,
  TabPanels,
  TabPanel,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  Select,
  SelectItem,
  Modal,
} from "@carbon/react";
import { Play, Calendar, Add, TrashCan } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { DrillWizard } from "../components/testing/DrillWizard";
import { useApplications } from "../hooks/useApplications";
import {
  useTests,
  useRunSandboxTest,
  useTestSchedules,
  useCreateTestSchedule,
  useDeleteTestSchedule,
  useUpdateTestSchedule,
} from "../hooks/useTesting";
import { formatDate } from "../utils/formatters";

const testStatusColors: Record<string, "green" | "blue" | "red" | "gray"> = {
  completed: "green",
  running: "blue",
  failed: "red",
  pending: "gray",
};

export default function TestPage() {
  const [selectedAppId, setSelectedAppId] = useState<string>("");
  const [showDrillWizard, setShowDrillWizard] = useState(false);
  const [drillAppId, setDrillAppId] = useState<string>("");
  const [showScheduleModal, setShowScheduleModal] = useState(false);
  const [scheduleAppId, setScheduleAppId] = useState<string>("");
  const [scheduleFrequency, setScheduleFrequency] = useState<string>("weekly");

  const { data: appsData } = useApplications();
  const apps = appsData?.items ?? [];

  const { data: tests, isLoading: testsLoading } = useTests();
  const runTest = useRunSandboxTest();

  const { data: schedules, isLoading: schedulesLoading } = useTestSchedules();
  const createSchedule = useCreateTestSchedule();
  const deleteSchedule = useDeleteTestSchedule();
  const updateSchedule = useUpdateTestSchedule();

  const handleRunTest = () => {
    if (!selectedAppId) return;
    runTest.mutate(selectedAppId);
  };

  const handleStartDrill = (appId: string) => {
    setDrillAppId(appId);
    setShowDrillWizard(true);
  };

  const handleCreateSchedule = () => {
    if (!scheduleAppId) return;
    createSchedule.mutate(
      { application_id: scheduleAppId, frequency: scheduleFrequency },
      {
        onSuccess: () => {
          setShowScheduleModal(false);
          setScheduleAppId("");
        },
      },
    );
  };

  // Test history table data
  const testRows = (tests ?? []).map((t) => ({
    id: t.id,
    application: t.application_name,
    type: t.test_type,
    status: t.status,
    started: t.started_at ? formatDate(t.started_at) : "-",
    duration: t.duration_seconds != null ? `${Math.round(t.duration_seconds / 60)} min` : "-",
    result: t.result_summary ?? "-",
  }));

  const testHeaders = [
    { key: "application", header: "Application" },
    { key: "type", header: "Type" },
    { key: "status", header: "Status" },
    { key: "started", header: "Started" },
    { key: "duration", header: "Duration" },
    { key: "result", header: "Result" },
  ];

  if (showDrillWizard && drillAppId) {
    return (
      <>
        <PageHeader title="DR Drill" subtitle="Live disaster recovery drill with DNS cutover" />
        <DrillWizard
          applicationId={drillAppId}
          onComplete={() => setShowDrillWizard(false)}
          onCancel={() => setShowDrillWizard(false)}
        />
      </>
    );
  }

  return (
    <>
      <PageHeader title="DR Tests" subtitle="Validate your disaster recovery readiness" />

      <Tabs>
        <TabList aria-label="Test tabs">
          <Tab>Run Test</Tab>
          <Tab>Test History</Tab>
          <Tab>Schedules</Tab>
          <Tab>Drills</Tab>
        </TabList>
        <TabPanels>
          {/* Run Test Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <Tile style={{ padding: "1.5rem" }}>
                <h4 style={{ marginBottom: "1rem" }}>Run Sandbox Test</h4>
                <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
                  Run a non-destructive sandbox test against an application to validate recovery
                  readiness. This creates an isolated environment and does not impact production.
                </p>

                <div style={{ display: "flex", gap: "1rem", alignItems: "flex-end" }}>
                  <div style={{ flex: 1, maxWidth: "400px" }}>
                    <Select
                      id="test-app-select"
                      labelText="Select Application"
                      value={selectedAppId}
                      onChange={(e) => setSelectedAppId(e.target.value)}
                    >
                      <SelectItem value="" text="Choose an application..." />
                      {apps.map((app) => (
                        <SelectItem key={app.id} value={app.id} text={app.name} />
                      ))}
                    </Select>
                  </div>
                  <Button
                    kind="primary"
                    renderIcon={Play}
                    onClick={handleRunTest}
                    disabled={!selectedAppId || runTest.isPending}
                  >
                    {runTest.isPending ? "Starting Test..." : "Run Sandbox Test"}
                  </Button>
                </div>

                {runTest.isSuccess && (
                  <InlineNotification
                    kind="success"
                    title="Test Started"
                    subtitle="The sandbox test has been initiated. View progress in the Test History tab."
                    lowContrast
                    style={{ marginTop: "1rem" }}
                  />
                )}

                {runTest.isError && (
                  <InlineNotification
                    kind="error"
                    title="Failed to Start Test"
                    subtitle={(runTest.error as Error)?.message || "An unexpected error occurred"}
                    lowContrast
                    style={{ marginTop: "1rem" }}
                  />
                )}
              </Tile>
            </div>
          </TabPanel>

          {/* Test History Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              {testsLoading && <InlineLoading description="Loading test history..." />}

              {!testsLoading && testRows.length === 0 && (
                <EmptyState
                  title="No test history"
                  description="Run a DR test against an application to validate recovery readiness."
                />
              )}

              {testRows.length > 0 && (
                <DataTable rows={testRows} headers={testHeaders}>
                  {({ rows, headers, getHeaderProps, getRowProps, getTableProps }) => (
                    <Table {...getTableProps()}>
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
                                    <Tag type={testStatusColors[cell.value] ?? "gray"} size="sm">
                                      {cell.value}
                                    </Tag>
                                  ) : cell.info.header === "type" ? (
                                    <Tag
                                      type={cell.value === "drill" ? "purple" : "blue"}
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
            </div>
          </TabPanel>

          {/* Schedules Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: "1rem",
                }}
              >
                <p style={{ color: "var(--cds-text-secondary)" }}>
                  Manage recurring test schedules for automated DR validation.
                </p>
                <Button
                  kind="primary"
                  size="sm"
                  renderIcon={Add}
                  onClick={() => setShowScheduleModal(true)}
                >
                  Create Schedule
                </Button>
              </div>

              {schedulesLoading && <InlineLoading description="Loading schedules..." />}

              {!schedulesLoading && (!schedules || schedules.length === 0) && (
                <EmptyState
                  title="No test schedules"
                  description="Create a recurring test schedule to automatically validate DR readiness."
                  actionLabel="Create Schedule"
                  onAction={() => setShowScheduleModal(true)}
                />
              )}

              {schedules && schedules.length > 0 && (
                <div>
                  {schedules.map((schedule) => (
                    <Tile key={schedule.id} style={{ marginBottom: "0.5rem" }}>
                      <div
                        style={{
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                        }}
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
                            <Calendar size={16} />
                            <p style={{ fontWeight: 600 }}>{schedule.application_name}</p>
                            <Tag type={schedule.enabled ? "green" : "gray"} size="sm">
                              {schedule.enabled ? "Active" : "Paused"}
                            </Tag>
                          </div>
                          <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                            Frequency: {schedule.frequency} | Next:{" "}
                            {formatDate(schedule.next_run_at)}
                            {schedule.last_run_at && ` | Last: ${formatDate(schedule.last_run_at)}`}
                          </p>
                        </div>
                        <div style={{ display: "flex", gap: "0.5rem" }}>
                          <Button
                            kind="ghost"
                            size="sm"
                            onClick={() =>
                              updateSchedule.mutate({
                                id: schedule.id,
                                data: { enabled: !schedule.enabled },
                              })
                            }
                          >
                            {schedule.enabled ? "Pause" : "Enable"}
                          </Button>
                          <Button
                            kind="danger--ghost"
                            size="sm"
                            hasIconOnly
                            renderIcon={TrashCan}
                            iconDescription="Delete schedule"
                            onClick={() => deleteSchedule.mutate(schedule.id)}
                          />
                        </div>
                      </div>
                    </Tile>
                  ))}
                </div>
              )}
            </div>
          </TabPanel>

          {/* Drills Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              <Tile style={{ padding: "1.5rem" }}>
                <h4 style={{ marginBottom: "0.5rem" }}>DR Drill (Live Cutover)</h4>
                <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
                  A DR drill performs a real DNS cutover to the target region, verifies services are
                  running correctly, then cuts back to the primary region. This validates your full
                  recovery workflow including DNS propagation and service verification.
                </p>

                <InlineNotification
                  kind="warning"
                  title="Production Impact"
                  subtitle="DR drills route real production traffic to the DR site. Only run drills during approved maintenance windows."
                  lowContrast
                  hideCloseButton
                  style={{ marginBottom: "1rem" }}
                />

                <div style={{ display: "flex", gap: "1rem", alignItems: "flex-end" }}>
                  <div style={{ flex: 1, maxWidth: "400px" }}>
                    <Select
                      id="drill-app-select"
                      labelText="Select Application"
                      value={drillAppId}
                      onChange={(e) => setDrillAppId(e.target.value)}
                    >
                      <SelectItem value="" text="Choose an application..." />
                      {apps.map((app) => (
                        <SelectItem key={app.id} value={app.id} text={app.name} />
                      ))}
                    </Select>
                  </div>
                  <Button
                    kind="danger"
                    onClick={() => handleStartDrill(drillAppId)}
                    disabled={!drillAppId}
                  >
                    Start DR Drill
                  </Button>
                </div>
              </Tile>
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>

      {/* Create Schedule Modal */}
      <Modal
        open={showScheduleModal}
        onRequestClose={() => setShowScheduleModal(false)}
        modalHeading="Create Test Schedule"
        primaryButtonText="Create"
        secondaryButtonText="Cancel"
        onRequestSubmit={handleCreateSchedule}
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <Select
            id="schedule-app"
            labelText="Application"
            value={scheduleAppId}
            onChange={(e) => setScheduleAppId(e.target.value)}
          >
            <SelectItem value="" text="Select application..." />
            {apps.map((app) => (
              <SelectItem key={app.id} value={app.id} text={app.name} />
            ))}
          </Select>
          <Select
            id="schedule-frequency"
            labelText="Frequency"
            value={scheduleFrequency}
            onChange={(e) => setScheduleFrequency(e.target.value)}
          >
            <SelectItem value="daily" text="Daily" />
            <SelectItem value="weekly" text="Weekly" />
            <SelectItem value="monthly" text="Monthly" />
            <SelectItem value="quarterly" text="Quarterly" />
          </Select>
        </div>
      </Modal>
    </>
  );
}
