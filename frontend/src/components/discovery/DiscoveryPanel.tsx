import { useState } from "react";
import {
  Button,
  Select,
  SelectItem,
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableSelectAll,
  TableSelectRow,
  TableContainer,
  TableToolbar,
  TableToolbarContent,
  InlineLoading,
  InlineNotification,
  Tag,
  Tile,
} from "@carbon/react";
import { Search as SearchIcon, MagicWand } from "@carbon/icons-react";
import { useAccounts, useRegions } from "../../hooks/useSettings";
import { useStartScan, useScanStatus } from "../../hooks/useDiscovery";
import { discoveryApi } from "../../api/discovery";
import { REGIONS } from "../../utils/constants";
import type { Resource, GroupingSuggestion } from "../../types";

interface DiscoveryPanelProps {
  applicationId?: string;
  onAssign?: (resources: Resource[]) => void;
}

const RESOURCE_TYPE_LABELS: Record<string, string> = {
  vpc: "VPC",
  vsi: "Virtual Server",
  subnet: "Subnet",
  volume: "Block Volume",
  security_group: "Security Group",
};

export function DiscoveryPanel({ applicationId, onAssign }: DiscoveryPanelProps) {
  const [accountId, setAccountId] = useState("");
  const [region, setRegion] = useState("");
  const [scanId, setScanId] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<GroupingSuggestion[]>([]);
  const [suggestLoading, setSuggestLoading] = useState(false);

  const { data: accounts } = useAccounts();
  const { data: regions } = useRegions();
  const startScan = useStartScan();
  const { data: scanData } = useScanStatus(scanId);

  const handleScan = () => {
    if (!accountId || !region) return;
    setSuggestions([]);
    startScan.mutate(
      { accountId, region },
      {
        onSuccess: (data) => setScanId(data.scan_id),
      },
    );
  };

  const handleSuggestGroupings = async () => {
    setSuggestLoading(true);
    try {
      const data = await discoveryApi.suggestGroupings(accountId || undefined, region || undefined);
      setSuggestions(data.suggestions);
    } catch {
      // ignore
    } finally {
      setSuggestLoading(false);
    }
  };

  const isScanning = scanData?.status === "running" || startScan.isPending;
  const resources = scanData?.resources ?? [];

  const headers = [
    { key: "name", header: "Name" },
    { key: "resource_type", header: "Type" },
    { key: "region", header: "Region" },
    { key: "status", header: "Status" },
  ];

  const rows = resources.map((r) => ({
    id: r.id,
    name: r.name,
    resource_type: RESOURCE_TYPE_LABELS[r.resource_type] ?? r.resource_type,
    region: REGIONS.find((reg) => reg.name === r.region)?.displayName ?? r.region,
    status: r.status,
  }));

  const regionOptions =
    regions ??
    REGIONS.map((r) => ({ name: r.name, display_name: r.displayName, status: "available" }));

  return (
    <div>
      <div style={{ display: "flex", gap: "1rem", alignItems: "flex-end", marginBottom: "1rem" }}>
        <Select
          id="discovery-account"
          labelText="Account"
          value={accountId}
          onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setAccountId(e.target.value)}
          style={{ minWidth: "200px" }}
        >
          <SelectItem value="" text="Select account..." />
          {accounts?.map((a) => (
            <SelectItem key={a.id} value={a.id} text={a.name} />
          ))}
        </Select>

        <Select
          id="discovery-region"
          labelText="Region"
          value={region}
          onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setRegion(e.target.value)}
          style={{ minWidth: "200px" }}
        >
          <SelectItem value="" text="Select region..." />
          {regionOptions.map((r) => (
            <SelectItem key={r.name} value={r.name} text={r.display_name} />
          ))}
        </Select>

        <Button
          renderIcon={SearchIcon}
          onClick={handleScan}
          disabled={!accountId || !region || isScanning}
          size="md"
        >
          Scan
        </Button>
      </div>

      {isScanning && (
        <InlineLoading description="Scanning VPC resources..." style={{ marginBottom: "1rem" }} />
      )}

      {startScan.isError && (
        <InlineNotification
          kind="error"
          title="Scan failed"
          subtitle={startScan.error?.message ?? "Unknown error"}
          style={{ marginBottom: "1rem" }}
        />
      )}

      {scanData?.status === "completed" && resources.length === 0 && (
        <InlineNotification
          kind="info"
          title="No resources found"
          subtitle="Try a different region or account."
          style={{ marginBottom: "1rem" }}
        />
      )}

      {/* AI Grouping Suggestions */}
      {resources.length > 0 && (
        <div style={{ marginBottom: "1rem" }}>
          <Button
            kind="tertiary"
            renderIcon={MagicWand}
            onClick={handleSuggestGroupings}
            disabled={suggestLoading}
            size="sm"
          >
            {suggestLoading ? "Analyzing..." : "Suggest Groupings"}
          </Button>
          {suggestions.length > 0 && (
            <div style={{ marginTop: "0.5rem" }}>
              {suggestions.map((s, i) => (
                <Tile key={i} style={{ marginBottom: "0.25rem", padding: "0.5rem" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <div>
                      <strong>{s.name}</strong>
                      <span
                        style={{
                          color: "var(--cds-text-secondary)",
                          fontSize: "0.75rem",
                          marginLeft: "0.5rem",
                        }}
                      >
                        {s.reasoning}
                      </span>
                    </div>
                    <Tag type="blue" size="sm">
                      {s.confidence}% confidence
                    </Tag>
                  </div>
                  <div
                    style={{
                      marginTop: "0.25rem",
                      fontSize: "0.75rem",
                      color: "var(--cds-text-secondary)",
                    }}
                  >
                    {s.resource_ids.length} resources
                    {s.detected_roles.length > 0 && ` — roles: ${s.detected_roles.join(", ")}`}
                  </div>
                </Tile>
              ))}
            </div>
          )}
        </div>
      )}

      {resources.length > 0 && (
        <DataTable rows={rows} headers={headers} isSortable>
          {({
            rows: tableRows,
            headers: tableHeaders,
            getHeaderProps,
            getRowProps,
            getSelectionProps,
            getTableContainerProps,
            selectedRows,
          }: // eslint-disable-next-line @typescript-eslint/no-explicit-any
          any) => (
            <TableContainer {...getTableContainerProps()}>
              <TableToolbar>
                <TableToolbarContent>
                  <span style={{ flex: 1, fontSize: "0.875rem", padding: "0.5rem" }}>
                    {scanData?.resources_found ?? 0} resources discovered
                  </span>
                  {applicationId && onAssign && selectedRows.length > 0 && (
                    <Button
                      size="sm"
                      onClick={() => {
                        const selected = resources.filter((r) =>
                          selectedRows.some((sr: { id: string }) => sr.id === r.id),
                        );
                        onAssign(selected);
                      }}
                    >
                      Assign {selectedRows.length} to Application
                    </Button>
                  )}
                </TableToolbarContent>
              </TableToolbar>
              <Table>
                <TableHead>
                  <TableRow>
                    {applicationId && <TableSelectAll {...getSelectionProps()} />}
                    {tableHeaders.map(
                      (header: { key: string; header: string; getHeaderProps: () => object }) => (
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
                      cells: { id: string; value: string }[];
                      getRowProps: () => object;
                    }) => (
                      <TableRow key={row.id} {...getRowProps({ row })}>
                        {applicationId && <TableSelectRow {...getSelectionProps({ row })} />}
                        {row.cells.map((cell) => (
                          <TableCell key={cell.id}>{cell.value}</TableCell>
                        ))}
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
  );
}
