import { useState } from "react";
import {
  Button,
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
  Grid,
  Column,
} from "@carbon/react";
import { Checkmark, CheckmarkFilled } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { useAlerts, useAcknowledgeAlert, useResolveAlert } from "../hooks/useAlerts";

const SEVERITY_TAG: Record<string, { type: "red" | "magenta" | "blue"; label: string }> = {
  critical: { type: "red", label: "Critical" },
  warning: { type: "magenta", label: "Warning" },
  info: { type: "blue", label: "Info" },
};

export default function AlertsPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");

  const filters: Record<string, string> = {};
  if (statusFilter) filters.status = statusFilter;
  if (severityFilter) filters.severity = severityFilter;

  const { data: alerts, isLoading } = useAlerts(filters);
  const acknowledgeMutation = useAcknowledgeAlert();
  const resolveMutation = useResolveAlert();

  // Placeholder user ID for dev mode
  const devUserId = "00000000-0000-0000-0000-000000000000";

  const headers = [
    { key: "severity", header: "Severity" },
    { key: "title", header: "Title" },
    { key: "message", header: "Message" },
    { key: "status", header: "Status" },
    { key: "actions", header: "" },
  ];

  const rows = (alerts ?? []).map((a) => ({
    id: a.id,
    severity: a.severity,
    title: a.title,
    message: a.message,
    status: a.status,
    actions: "",
  }));

  return (
    <>
      <PageHeader title="Alerts" subtitle="Active alerts and notifications" />

      <Grid narrow style={{ marginBottom: "1rem" }}>
        <Column lg={4} md={4} sm={4}>
          <Select
            id="status-filter"
            labelText="Status"
            value={statusFilter}
            onChange={(e: React.ChangeEvent<HTMLSelectElement>) =>
              setStatusFilter(e.target.value)
            }
          >
            <SelectItem value="" text="All statuses" />
            <SelectItem value="active" text="Active" />
            <SelectItem value="acknowledged" text="Acknowledged" />
            <SelectItem value="resolved" text="Resolved" />
          </Select>
        </Column>
        <Column lg={4} md={4} sm={4}>
          <Select
            id="severity-filter"
            labelText="Severity"
            value={severityFilter}
            onChange={(e: React.ChangeEvent<HTMLSelectElement>) =>
              setSeverityFilter(e.target.value)
            }
          >
            <SelectItem value="" text="All severities" />
            <SelectItem value="critical" text="Critical" />
            <SelectItem value="warning" text="Warning" />
            <SelectItem value="info" text="Info" />
          </Select>
        </Column>
      </Grid>

      {isLoading && <InlineLoading description="Loading alerts..." />}

      {!isLoading && rows.length === 0 && (
        <EmptyState
          title="No alerts"
          description="When issues are detected, alerts will appear here."
        />
      )}

      {rows.length > 0 && (
        <DataTable rows={rows} headers={headers}>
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
                    }) => {
                      const alertStatus = row.cells.find(
                        (c) => c.info.header === "Status",
                      )?.value;
                      return (
                        <TableRow key={row.id} {...getRowProps({ row })}>
                          {row.cells.map((cell) => {
                            if (cell.info.header === "Severity") {
                              const sev = SEVERITY_TAG[cell.value];
                              return (
                                <TableCell key={cell.id}>
                                  <Tag type={sev?.type ?? "gray"} size="sm">
                                    {sev?.label ?? cell.value}
                                  </Tag>
                                </TableCell>
                              );
                            }
                            if (cell.info.header === "Status") {
                              return (
                                <TableCell key={cell.id}>
                                  <Tag
                                    type={
                                      cell.value === "active"
                                        ? "red"
                                        : cell.value === "acknowledged"
                                          ? "blue"
                                          : "green"
                                    }
                                    size="sm"
                                  >
                                    {cell.value}
                                  </Tag>
                                </TableCell>
                              );
                            }
                            if (cell.info.header === "") {
                              return (
                                <TableCell key={cell.id}>
                                  <div style={{ display: "flex", gap: "0.25rem" }}>
                                    {alertStatus === "active" && (
                                      <Button
                                        kind="ghost"
                                        size="sm"
                                        hasIconOnly
                                        renderIcon={Checkmark}
                                        iconDescription="Acknowledge"
                                        onClick={() =>
                                          acknowledgeMutation.mutate({
                                            alertId: row.id,
                                            userId: devUserId,
                                          })
                                        }
                                      />
                                    )}
                                    {alertStatus !== "resolved" && (
                                      <Button
                                        kind="ghost"
                                        size="sm"
                                        hasIconOnly
                                        renderIcon={CheckmarkFilled}
                                        iconDescription="Resolve"
                                        onClick={() => resolveMutation.mutate(row.id)}
                                      />
                                    )}
                                  </div>
                                </TableCell>
                              );
                            }
                            return <TableCell key={cell.id}>{cell.value}</TableCell>;
                          })}
                        </TableRow>
                      );
                    },
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </DataTable>
      )}
    </>
  );
}
