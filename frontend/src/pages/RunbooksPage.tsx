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
  Modal,
  TextInput,
  TextArea,
} from "@carbon/react";
import { Add, Edit } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { EmptyState } from "../components/common/EmptyState";
import { RunbookEditor } from "../components/runbooks/RunbookEditor";
import { useRunbooks, useCreateRunbook } from "../hooks/useRunbooks";
import { useApplications } from "../hooks/useApplications";
import type { Runbook } from "../types";

export default function RunbooksPage() {
  const [selectedAppId, setSelectedAppId] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [editingRunbook, setEditingRunbook] = useState<Runbook | null>(null);
  const [newName, setNewName] = useState("");
  const [newDescription, setNewDescription] = useState("");

  const { data: appsData } = useApplications(1, 100);
  const { data: runbooks, isLoading } = useRunbooks(selectedAppId || undefined);
  const createMutation = useCreateRunbook();

  const handleCreate = () => {
    if (!selectedAppId || !newName.trim()) return;
    createMutation.mutate(
      {
        application_id: selectedAppId,
        name: newName.trim(),
        description: newDescription.trim(),
      },
      {
        onSuccess: () => {
          setCreateOpen(false);
          setNewName("");
          setNewDescription("");
        },
      },
    );
  };

  const headers = [
    { key: "name", header: "Name" },
    { key: "steps", header: "Steps" },
    { key: "default", header: "Default" },
    { key: "actions", header: "" },
  ];

  const rows = (runbooks ?? []).map((rb) => {
    let stepCount = 0;
    try {
      stepCount = JSON.parse(rb.steps_json || "[]").length;
    } catch {
      stepCount = 0;
    }
    return {
      id: rb.id,
      name: rb.name,
      steps: String(stepCount),
      default: rb.is_default ? "yes" : "no",
      actions: "",
    };
  });

  if (editingRunbook) {
    return (
      <>
        <PageHeader
          title="Edit Runbook"
          subtitle={editingRunbook.name}
          actions={
            <Button kind="secondary" size="sm" onClick={() => setEditingRunbook(null)}>
              Back to List
            </Button>
          }
        />
        <RunbookEditor runbook={editingRunbook} onSaved={() => setEditingRunbook(null)} />
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Runbooks"
        subtitle="Recovery runbooks and step sequences"
        actions={
          <Button
            renderIcon={Add}
            onClick={() => setCreateOpen(true)}
            disabled={!selectedAppId}
          >
            Create Runbook
          </Button>
        }
      />

      <Grid narrow style={{ marginBottom: "1rem" }}>
        <Column lg={4} md={4} sm={4}>
          <Select
            id="app-filter"
            labelText="Application"
            value={selectedAppId}
            onChange={(e: React.ChangeEvent<HTMLSelectElement>) =>
              setSelectedAppId(e.target.value)
            }
          >
            <SelectItem value="" text="All applications" />
            {(appsData?.items ?? []).map((app) => (
              <SelectItem key={app.id} value={app.id} text={app.name} />
            ))}
          </Select>
        </Column>
      </Grid>

      {isLoading && <InlineLoading description="Loading runbooks..." />}

      {!isLoading && rows.length === 0 && (
        <EmptyState
          title="No runbooks yet"
          description={
            selectedAppId
              ? "Create a runbook to define recovery step sequences for this application."
              : "Select an application to view its runbooks, or view all runbooks."
          }
          actionLabel={selectedAppId ? "Create Runbook" : undefined}
          onAction={selectedAppId ? () => setCreateOpen(true) : undefined}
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
                    {tableHeaders.map((header: { key: string; header: string }) => (
                      <TableHeader key={header.key} {...getHeaderProps({ header })}>
                        {header.header}
                      </TableHeader>
                    ))}
                  </TableRow>
                </TableHead>
                <TableBody>
                  {tableRows.map(
                    (row: {
                      id: string;
                      cells: { id: string; info: { header: string }; value: string }[];
                    }) => (
                      <TableRow key={row.id} {...getRowProps({ row })}>
                        {row.cells.map((cell) => {
                          if (cell.info.header === "Default") {
                            return (
                              <TableCell key={cell.id}>
                                {cell.value === "yes" && (
                                  <Tag type="blue" size="sm">
                                    Default
                                  </Tag>
                                )}
                              </TableCell>
                            );
                          }
                          if (cell.info.header === "") {
                            return (
                              <TableCell key={cell.id}>
                                <Button
                                  kind="ghost"
                                  size="sm"
                                  renderIcon={Edit}
                                  iconDescription="Edit runbook"
                                  onClick={() => {
                                    const rb = (runbooks ?? []).find((r) => r.id === row.id);
                                    if (rb) setEditingRunbook(rb);
                                  }}
                                >
                                  Edit
                                </Button>
                              </TableCell>
                            );
                          }
                          return <TableCell key={cell.id}>{cell.value}</TableCell>;
                        })}
                      </TableRow>
                    ),
                  )}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </DataTable>
      )}

      <Modal
        open={createOpen}
        onRequestClose={() => setCreateOpen(false)}
        onRequestSubmit={handleCreate}
        modalHeading="Create Runbook"
        primaryButtonText={createMutation.isPending ? "Creating..." : "Create"}
        primaryButtonDisabled={!newName.trim() || createMutation.isPending}
        secondaryButtonText="Cancel"
      >
        <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
          <TextInput
            id="runbook-name"
            labelText="Name"
            placeholder="e.g., Standard Failover"
            value={newName}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setNewName(e.target.value)}
          />
          <TextArea
            id="runbook-description"
            labelText="Description"
            placeholder="Describe the purpose of this runbook..."
            value={newDescription}
            onChange={(e: React.ChangeEvent<HTMLTextAreaElement>) =>
              setNewDescription(e.target.value)
            }
          />
        </div>
      </Modal>
    </>
  );
}
