import { useState } from "react";
import {
  Button,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableContainer,
  Tag,
  InlineLoading,
} from "@carbon/react";
import { Add, TrashCan, ChevronUp, ChevronDown, Save } from "@carbon/icons-react";
import { StepLibrary } from "./StepLibrary";
import { useUpdateRunbook } from "../../hooks/useRunbooks";
import type { Runbook, RunbookStepEntry, RunbookStepAction } from "../../types";

const ACTION_LABELS: Record<RunbookStepAction, string> = {
  dns_update: "DNS Update",
  lb_activate: "LB Activate",
  health_check: "Health Check",
  script: "Script",
  wait: "Wait",
  approval_gate: "Approval Gate",
  notification: "Notification",
};

const ACTION_TAG_TYPE: Record<
  RunbookStepAction,
  "blue" | "green" | "magenta" | "purple" | "teal" | "cyan" | "gray"
> = {
  dns_update: "blue",
  lb_activate: "cyan",
  health_check: "green",
  script: "magenta",
  wait: "teal",
  approval_gate: "purple",
  notification: "gray",
};

interface RunbookEditorProps {
  runbook: Runbook;
  onSaved?: () => void;
}

export function RunbookEditor({ runbook, onSaved }: RunbookEditorProps) {
  const [steps, setSteps] = useState<RunbookStepEntry[]>(() => {
    try {
      return JSON.parse(runbook.steps_json || "[]");
    } catch {
      return [];
    }
  });
  const [libraryOpen, setLibraryOpen] = useState(false);

  const updateMutation = useUpdateRunbook();

  const moveStep = (index: number, direction: "up" | "down") => {
    const newSteps = [...steps];
    const targetIndex = direction === "up" ? index - 1 : index + 1;
    if (targetIndex < 0 || targetIndex >= newSteps.length) return;

    const current = newSteps[index];
    const target = newSteps[targetIndex];
    if (!current || !target) return;
    newSteps[index] = target;
    newSteps[targetIndex] = current;
    // Recalculate order values
    newSteps.forEach((s, i) => (s.order = i + 1));
    setSteps(newSteps);
  };

  const removeStep = (index: number) => {
    const newSteps = steps.filter((_, i) => i !== index);
    newSteps.forEach((s, i) => (s.order = i + 1));
    setSteps(newSteps);
  };

  const handleAddStep = (step: Omit<RunbookStepEntry, "order">) => {
    const newStep: RunbookStepEntry = {
      ...step,
      order: steps.length + 1,
    };
    setSteps([...steps, newStep]);
    setLibraryOpen(false);
  };

  const handleSave = () => {
    updateMutation.mutate(
      {
        runbookId: runbook.id,
        data: { steps_json: JSON.stringify(steps) },
      },
      {
        onSuccess: () => onSaved?.(),
      },
    );
  };

  const headers = [
    { key: "order", header: "#" },
    { key: "name", header: "Step Name" },
    { key: "action", header: "Action Type" },
    { key: "controls", header: "" },
  ];

  const rows = steps.map((step, index) => ({
    id: `${step.step_id}-${index}`,
    order: String(index + 1),
    name: step.name,
    action: step.action,
    controls: "",
    _index: index,
  }));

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
        <h4>{runbook.name}</h4>
        <div style={{ display: "flex", gap: "0.5rem" }}>
          <Button kind="tertiary" size="sm" renderIcon={Add} onClick={() => setLibraryOpen(true)}>
            Add Step
          </Button>
          <Button
            kind="primary"
            size="sm"
            renderIcon={Save}
            onClick={handleSave}
            disabled={updateMutation.isPending}
          >
            {updateMutation.isPending ? "Saving..." : "Save"}
          </Button>
        </div>
      </div>

      {updateMutation.isPending && <InlineLoading description="Saving runbook..." />}

      {steps.length === 0 ? (
        <div style={{ textAlign: "center", padding: "2rem", color: "var(--cds-text-secondary)" }}>
          <p>No steps added yet. Click "Add Step" to add steps from the step library.</p>
        </div>
      ) : (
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
                    }) => {
                      const rowIndex = rows.find((r) => r.id === row.id)?._index ?? 0;
                      return (
                        <TableRow key={row.id} {...getRowProps({ row })}>
                          {row.cells.map((cell) => {
                            if (cell.info.header === "Action Type") {
                              const action = cell.value as RunbookStepAction;
                              return (
                                <TableCell key={cell.id}>
                                  <Tag type={ACTION_TAG_TYPE[action] ?? "gray"} size="sm">
                                    {ACTION_LABELS[action] ?? cell.value}
                                  </Tag>
                                </TableCell>
                              );
                            }
                            if (cell.info.header === "") {
                              return (
                                <TableCell key={cell.id}>
                                  <div style={{ display: "flex", gap: "0.25rem" }}>
                                    <Button
                                      kind="ghost"
                                      size="sm"
                                      hasIconOnly
                                      renderIcon={ChevronUp}
                                      iconDescription="Move up"
                                      disabled={rowIndex === 0}
                                      onClick={() => moveStep(rowIndex, "up")}
                                    />
                                    <Button
                                      kind="ghost"
                                      size="sm"
                                      hasIconOnly
                                      renderIcon={ChevronDown}
                                      iconDescription="Move down"
                                      disabled={rowIndex === steps.length - 1}
                                      onClick={() => moveStep(rowIndex, "down")}
                                    />
                                    <Button
                                      kind="danger--ghost"
                                      size="sm"
                                      hasIconOnly
                                      renderIcon={TrashCan}
                                      iconDescription="Remove step"
                                      onClick={() => removeStep(rowIndex)}
                                    />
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

      <StepLibrary
        open={libraryOpen}
        onClose={() => setLibraryOpen(false)}
        onAddStep={handleAddStep}
      />
    </div>
  );
}
