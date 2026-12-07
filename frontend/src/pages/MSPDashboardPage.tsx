import { useState } from "react";
import {
  Grid,
  Column,
  Tile,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableContainer,
  Button,
  Modal,
  TextInput,
  InlineLoading,
  InlineNotification,
  Tag,
} from "@carbon/react";
import { Add } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { ConfidenceScore } from "../components/common/ConfidenceScore";
import apiClient from "../api/client";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import type { MSPOverview } from "../types";

export default function MSPDashboardPage() {
  const queryClient = useQueryClient();
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newSlug, setNewSlug] = useState("");
  const [maxApps, setMaxApps] = useState("");

  const { data: overview, isLoading } = useQuery<MSPOverview>({
    queryKey: ["msp-overview"],
    queryFn: async () => (await apiClient.get("/tenants/dashboard")).data,
  });

  const createTenant = useMutation({
    mutationFn: async (data: {
      name: string;
      slug: string;
      tenant_type: string;
      max_applications?: number;
    }) => (await apiClient.post("/tenants", data)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tenants"] });
      queryClient.invalidateQueries({ queryKey: ["msp-overview"] });
      setCreateOpen(false);
      setNewName("");
      setNewSlug("");
      setMaxApps("");
    },
  });

  const suspendTenant = useMutation({
    mutationFn: async (id: string) => (await apiClient.post(`/tenants/${id}/suspend`)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tenants"] });
    },
  });

  if (isLoading) {
    return (
      <>
        <PageHeader title="MSP Dashboard" subtitle="Manage tenants and view aggregated metrics" />
        <InlineLoading description="Loading dashboard..." />
      </>
    );
  }

  const headers = [
    { key: "name", header: "Tenant" },
    { key: "application_count", header: "Applications" },
    { key: "resource_count", header: "Resources" },
    { key: "average_confidence", header: "Avg Confidence" },
    { key: "status", header: "Status" },
    { key: "actions", header: "" },
  ];

  const rows = (overview?.tenants ?? []).map((t) => ({
    id: t.tenant_id,
    name: t.tenant_name,
    application_count: t.application_count,
    resource_count: t.resource_count,
    average_confidence: t.average_confidence,
    status: "active",
    actions: "",
  }));

  return (
    <>
      <PageHeader
        title="MSP Dashboard"
        subtitle="Manage tenants and view aggregated metrics"
        actions={
          <Button renderIcon={Add} onClick={() => setCreateOpen(true)}>
            Add Tenant
          </Button>
        }
      />

      {/* Summary */}
      {overview && (
        <Grid narrow>
          <Column lg={4} md={4} sm={4}>
            <Tile style={{ height: "100%" }}>
              <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                Total Tenants
              </p>
              <h2 style={{ margin: "0.5rem 0" }}>{overview.total_tenants}</h2>
            </Tile>
          </Column>
          <Column lg={4} md={4} sm={4}>
            <Tile style={{ height: "100%" }}>
              <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                Total Applications
              </p>
              <h2 style={{ margin: "0.5rem 0" }}>{overview.total_applications}</h2>
            </Tile>
          </Column>
          <Column lg={4} md={4} sm={4}>
            <Tile style={{ height: "100%" }}>
              <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                Total Resources
              </p>
              <h2 style={{ margin: "0.5rem 0" }}>{overview.total_resources}</h2>
            </Tile>
          </Column>
          <Column lg={4} md={4} sm={4}>
            <Tile style={{ height: "100%" }}>
              <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                Avg Confidence
              </p>
              <ConfidenceScore score={overview.average_confidence} />
            </Tile>
          </Column>
        </Grid>
      )}

      {/* Tenant Table */}
      <div style={{ marginTop: "2rem" }}>
        <h3 style={{ marginBottom: "1rem" }}>Tenants</h3>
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
                      cells: { id: string; info: { header: string }; value: unknown }[];
                    }) => (
                      <TableRow key={row.id} {...getRowProps({ row })}>
                        {row.cells.map((cell) =>
                          cell.info.header === "Avg Confidence" ? (
                            <TableCell key={cell.id}>
                              <ConfidenceScore score={cell.value as number} />
                            </TableCell>
                          ) : cell.info.header === "Status" ? (
                            <TableCell key={cell.id}>
                              <Tag type="green" size="sm">
                                {cell.value as string}
                              </Tag>
                            </TableCell>
                          ) : cell.info.header === "" ? (
                            <TableCell key={cell.id}>
                              <Button
                                kind="ghost"
                                size="sm"
                                onClick={() => suspendTenant.mutate(row.id)}
                              >
                                Suspend
                              </Button>
                            </TableCell>
                          ) : (
                            <TableCell key={cell.id}>{cell.value as string}</TableCell>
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
      </div>

      {/* Create Tenant Modal */}
      <Modal
        open={createOpen}
        onRequestClose={() => setCreateOpen(false)}
        modalHeading="Create Tenant"
        primaryButtonText="Create"
        secondaryButtonText="Cancel"
        onRequestSubmit={() =>
          createTenant.mutate({
            name: newName,
            slug: newSlug || newName.toLowerCase().replace(/\s+/g, "-"),
            tenant_type: "msp_child",
            max_applications: maxApps ? parseInt(maxApps) : undefined,
          })
        }
        primaryButtonDisabled={!newName}
      >
        <TextInput
          id="tenant-name"
          labelText="Tenant Name"
          placeholder="e.g., Acme Corp"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          style={{ marginBottom: "1rem" }}
        />
        <TextInput
          id="tenant-slug"
          labelText="Slug (optional)"
          placeholder="e.g., acme-corp"
          value={newSlug}
          onChange={(e) => setNewSlug(e.target.value)}
          style={{ marginBottom: "1rem" }}
        />
        <TextInput
          id="tenant-max-apps"
          labelText="Max Applications (optional)"
          placeholder="e.g., 50"
          value={maxApps}
          onChange={(e) => setMaxApps(e.target.value)}
        />
        {createTenant.isError && (
          <InlineNotification
            kind="error"
            title="Failed to create tenant"
            style={{ marginTop: "1rem" }}
          />
        )}
      </Modal>
    </>
  );
}
