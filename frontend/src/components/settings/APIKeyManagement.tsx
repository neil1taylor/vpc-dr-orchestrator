import { useState } from "react";
import {
  Button,
  TextInput,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableContainer,
  Modal,
  Tag,
  InlineNotification,
  Checkbox,
  Tile,
  CopyButton,
} from "@carbon/react";
import { Add, TrashCan } from "@carbon/icons-react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import apiClient from "../../api/client";
import type { APIKey, APIKeyCreated } from "../../types";

const AVAILABLE_SCOPES = [
  { id: "read:applications", label: "Read Applications" },
  { id: "write:applications", label: "Write Applications" },
  { id: "read:resources", label: "Read Resources" },
  { id: "read:reports", label: "Read Reports" },
  { id: "write:recovery", label: "Initiate Recovery" },
  { id: "read:replication", label: "Read Replication" },
  { id: "admin", label: "Admin (Full Access)" },
];

export function APIKeyManagement() {
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<Set<string>>(new Set());
  const [createdKey, setCreatedKey] = useState<string | null>(null);

  const { data: keys } = useQuery<APIKey[]>({
    queryKey: ["api-keys"],
    queryFn: async () => {
      const resp = await apiClient.get("/settings/api-keys");
      return resp.data.items ?? resp.data;
    },
  });

  const createKey = useMutation({
    mutationFn: async (data: { name: string; scopes: string[] }) =>
      (await apiClient.post("/settings/api-keys", data)).data as APIKeyCreated,
    onSuccess: (data) => {
      setCreatedKey(data.raw_key);
      queryClient.invalidateQueries({ queryKey: ["api-keys"] });
      setNewName("");
      setSelectedScopes(new Set());
    },
  });

  const revokeKey = useMutation({
    mutationFn: async (id: string) => (await apiClient.delete(`/settings/api-keys/${id}`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["api-keys"] }),
  });

  const headers = [
    { key: "name", header: "Name" },
    { key: "key_prefix", header: "Key" },
    { key: "scopes", header: "Scopes" },
    { key: "status", header: "Status" },
    { key: "last_used_at", header: "Last Used" },
    { key: "actions", header: "" },
  ];

  const rows = (keys ?? []).map((k) => ({
    id: k.id,
    name: k.name,
    key_prefix: `${k.key_prefix}...`,
    scopes: k.scopes.join(", "),
    status: k.status,
    last_used_at: k.last_used_at ? new Date(k.last_used_at).toLocaleDateString() : "Never",
    actions: "",
  }));

  const toggleScope = (scope: string) => {
    setSelectedScopes((prev) => {
      const next = new Set(prev);
      if (next.has(scope)) next.delete(scope);
      else next.add(scope);
      return next;
    });
  };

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
        <h4>API Keys</h4>
        <Button renderIcon={Add} size="sm" onClick={() => setCreateOpen(true)}>
          Create API Key
        </Button>
      </div>

      {createdKey && (
        <InlineNotification
          kind="warning"
          title="Save your API key"
          subtitle="This key will only be shown once. Copy it now."
          lowContrast
          style={{ marginBottom: "1rem" }}
          onClose={() => setCreatedKey(null)}
        >
          <Tile
            style={{ marginTop: "0.5rem", display: "flex", alignItems: "center", gap: "0.5rem" }}
          >
            <code style={{ flex: 1, fontSize: "0.875rem", wordBreak: "break-all" }}>
              {createdKey}
            </code>
            <CopyButton
              onClick={() => navigator.clipboard.writeText(createdKey)}
              feedback="Copied!"
            />
          </Tile>
        </InlineNotification>
      )}

      {keys && keys.length === 0 ? (
        <p style={{ color: "var(--cds-text-secondary)" }}>
          No API keys created yet. Create one to enable programmatic access.
        </p>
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
                    }) => (
                      <TableRow key={row.id} {...getRowProps({ row })}>
                        {row.cells.map((cell) =>
                          cell.info.header === "Status" ? (
                            <TableCell key={cell.id}>
                              <Tag type={cell.value === "active" ? "green" : "red"} size="sm">
                                {cell.value}
                              </Tag>
                            </TableCell>
                          ) : cell.info.header === "" ? (
                            <TableCell key={cell.id}>
                              <Button
                                kind="danger--ghost"
                                size="sm"
                                hasIconOnly
                                renderIcon={TrashCan}
                                iconDescription="Revoke"
                                onClick={() => revokeKey.mutate(row.id)}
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

      {/* Create API Key Modal */}
      <Modal
        open={createOpen}
        onRequestClose={() => setCreateOpen(false)}
        modalHeading="Create API Key"
        primaryButtonText="Create"
        secondaryButtonText="Cancel"
        onRequestSubmit={() =>
          createKey.mutate({
            name: newName,
            scopes: Array.from(selectedScopes),
          })
        }
        primaryButtonDisabled={!newName || selectedScopes.size === 0}
      >
        <TextInput
          id="key-name"
          labelText="Key Name"
          placeholder="e.g., CI/CD Pipeline"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          style={{ marginBottom: "1rem" }}
        />
        <p style={{ fontSize: "0.875rem", marginBottom: "0.5rem" }}>Scopes</p>
        {AVAILABLE_SCOPES.map((scope) => (
          <Checkbox
            key={scope.id}
            id={`scope-${scope.id}`}
            labelText={scope.label}
            checked={selectedScopes.has(scope.id)}
            onChange={() => toggleScope(scope.id)}
          />
        ))}
        {createKey.isError && (
          <InlineNotification
            kind="error"
            title="Failed to create key"
            style={{ marginTop: "1rem" }}
          />
        )}
      </Modal>
    </div>
  );
}
