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
} from "@carbon/react";
import { DocumentPdf } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { CostBreakdown } from "../components/dashboard/CostBreakdown";
import { CostRecommendations } from "../components/dashboard/CostRecommendations";
import {
  useExecutiveReport,
  useComplianceEntries,
  useCostSummary,
  useCostTrend,
  useGenerateReport,
} from "../hooks/useDashboard";
import { formatCurrency } from "../utils/formatters";
import { confidenceLabel, confidenceColor } from "../utils/confidence";
import { DR_TIERS } from "../utils/constants";
import type { DRTier } from "../types";

export default function ReportsPage() {
  const [reportFormat, setReportFormat] = useState<"pdf" | "docx">("pdf");

  const { data: executive, isLoading: execLoading } = useExecutiveReport();
  const { data: compliance, isLoading: compLoading } = useComplianceEntries();
  const { data: costSummary } = useCostSummary();
  const { data: costTrend } = useCostTrend();
  const generateReport = useGenerateReport();

  const handleGenerateReport = () => {
    generateReport.mutate(reportFormat, {
      onSuccess: (data) => {
        if (data.download_url) {
          window.open(data.download_url, "_blank");
        }
      },
    });
  };

  // Compliance table data
  const complianceRows = (compliance ?? []).map((entry, idx) => ({
    id: `comp-${idx}`,
    application: entry.application_name,
    tier: entry.tier,
    rpo_target: entry.rpo_target,
    rpo_actual: entry.rpo_actual,
    rpo_compliant: entry.rpo_compliant,
    rto_target: entry.rto_target,
    rto_actual: entry.rto_actual ?? "-",
    rto_compliant: entry.rto_compliant,
    last_test: entry.last_test_date ?? "Never",
    evidence: entry.test_evidence ?? "-",
  }));

  const complianceHeaders = [
    { key: "application", header: "Application" },
    { key: "tier", header: "Tier" },
    { key: "rpo_target", header: "RPO Target" },
    { key: "rpo_actual", header: "RPO Actual" },
    { key: "rpo_compliant", header: "RPO" },
    { key: "rto_target", header: "RTO Target" },
    { key: "rto_actual", header: "RTO Actual" },
    { key: "rto_compliant", header: "RTO" },
    { key: "last_test", header: "Last Test" },
  ];

  return (
    <>
      <PageHeader
        title="Reports"
        subtitle="Compliance, analytics, and cost reporting"
        actions={
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "flex-end" }}>
            <Select
              id="report-format"
              labelText=""
              size="sm"
              value={reportFormat}
              onChange={(e) => setReportFormat(e.target.value as "pdf" | "docx")}
              style={{ width: "100px" }}
            >
              <SelectItem value="pdf" text="PDF" />
              <SelectItem value="docx" text="DOCX" />
            </Select>
            <Button
              kind="primary"
              size="sm"
              renderIcon={DocumentPdf}
              onClick={handleGenerateReport}
              disabled={generateReport.isPending}
            >
              {generateReport.isPending ? "Generating..." : "Generate Report"}
            </Button>
          </div>
        }
      />

      {generateReport.isSuccess && (
        <InlineNotification
          kind="success"
          title="Report Generated"
          subtitle="Your report is ready for download."
          lowContrast
          style={{ marginBottom: "1rem" }}
        />
      )}

      {generateReport.isError && (
        <InlineNotification
          kind="error"
          title="Report Generation Failed"
          subtitle={(generateReport.error as Error)?.message || "An unexpected error occurred"}
          lowContrast
          style={{ marginBottom: "1rem" }}
        />
      )}

      <Tabs>
        <TabList aria-label="Report tabs">
          <Tab>Executive</Tab>
          <Tab>Compliance</Tab>
          <Tab>Cost</Tab>
        </TabList>
        <TabPanels>
          {/* Executive Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              {execLoading && <InlineLoading description="Loading executive summary..." />}

              {executive && (
                <div>
                  {/* Overall readiness */}
                  <Tile style={{ marginBottom: "1rem", textAlign: "center", padding: "2rem" }}>
                    <p style={{ color: "var(--cds-text-secondary)", marginBottom: "0.5rem" }}>
                      Overall DR Readiness
                    </p>
                    <h1 style={{ fontSize: "3rem", margin: "0.5rem 0" }}>
                      {executive.overall_readiness}%
                    </h1>
                    <Tag type={confidenceColor(executive.overall_readiness)} size="md">
                      {confidenceLabel(executive.overall_readiness)}
                    </Tag>
                  </Tile>

                  {/* Key metrics grid */}
                  <div
                    style={{
                      display: "grid",
                      gridTemplateColumns: "repeat(4, 1fr)",
                      gap: "1rem",
                      marginBottom: "1rem",
                    }}
                  >
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Total Applications
                      </p>
                      <h3 style={{ margin: "0.5rem 0" }}>{executive.total_applications}</h3>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Protected
                      </p>
                      <h3 style={{ margin: "0.5rem 0", color: "var(--cds-support-success)" }}>
                        {executive.protected_count}
                      </h3>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        {executive.total_applications > 0
                          ? `${Math.round((executive.protected_count / executive.total_applications) * 100)}%`
                          : "0%"}
                      </p>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        At Risk
                      </p>
                      <h3
                        style={{
                          margin: "0.5rem 0",
                          color:
                            executive.at_risk_count > 0 ? "var(--cds-support-error)" : undefined,
                        }}
                      >
                        {executive.at_risk_count}
                      </h3>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Avg Confidence
                      </p>
                      <h3 style={{ margin: "0.5rem 0" }}>{executive.average_confidence}%</h3>
                    </Tile>
                  </div>

                  {/* Test and RTO/RPO metrics */}
                  <div
                    style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "1rem" }}
                  >
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Tests Run
                      </p>
                      <h3 style={{ margin: "0.5rem 0" }}>{executive.total_tests_run}</h3>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Tests Passed
                      </p>
                      <h3 style={{ margin: "0.5rem 0", color: "var(--cds-support-success)" }}>
                        {executive.tests_passed}
                      </h3>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        {executive.total_tests_run > 0
                          ? `${Math.round((executive.tests_passed / executive.total_tests_run) * 100)}% pass rate`
                          : "No tests"}
                      </p>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Mean RPO
                      </p>
                      <h3 style={{ margin: "0.5rem 0" }}>{executive.mean_rpo_hours}h</h3>
                    </Tile>
                    <Tile style={{ textAlign: "center" }}>
                      <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.75rem" }}>
                        Mean RTO
                      </p>
                      <h3 style={{ margin: "0.5rem 0" }}>{executive.mean_rto_hours}h</h3>
                    </Tile>
                  </div>
                </div>
              )}
            </div>
          </TabPanel>

          {/* Compliance Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              {compLoading && <InlineLoading description="Loading compliance data..." />}

              {!compLoading && complianceRows.length === 0 && (
                <Tile>
                  <p style={{ color: "var(--cds-text-secondary)" }}>
                    No compliance data available. Configure applications and enable replication to
                    track RPO/RTO compliance.
                  </p>
                </Tile>
              )}

              {complianceRows.length > 0 && (
                <DataTable rows={complianceRows} headers={complianceHeaders}>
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
                              {row.cells.map((cell) => {
                                if (cell.info.header === "tier") {
                                  const tier = DR_TIERS[cell.value as DRTier];
                                  return (
                                    <TableCell key={cell.id}>
                                      <Tag
                                        type={
                                          (tier?.color ?? "gray") as
                                            | "green"
                                            | "blue"
                                            | "purple"
                                            | "gray"
                                        }
                                        size="sm"
                                      >
                                        {tier?.label ?? cell.value}
                                      </Tag>
                                    </TableCell>
                                  );
                                }
                                if (
                                  cell.info.header === "rpo_compliant" ||
                                  cell.info.header === "rto_compliant"
                                ) {
                                  return (
                                    <TableCell key={cell.id}>
                                      <Tag type={cell.value ? "green" : "red"} size="sm">
                                        {cell.value ? "Compliant" : "Non-Compliant"}
                                      </Tag>
                                    </TableCell>
                                  );
                                }
                                return <TableCell key={cell.id}>{cell.value}</TableCell>;
                              })}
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

          {/* Cost Tab */}
          <TabPanel>
            <div style={{ marginTop: "1rem" }}>
              {/* Cost summary tile */}
              {costSummary && (
                <Tile style={{ marginBottom: "1.5rem", textAlign: "center", padding: "1.5rem" }}>
                  <p style={{ color: "var(--cds-text-secondary)", marginBottom: "0.25rem" }}>
                    Total Monthly DR Cost
                  </p>
                  <h2>{formatCurrency(costSummary.total_monthly)}/mo</h2>
                  <p
                    style={{
                      color: "var(--cds-text-secondary)",
                      fontSize: "0.75rem",
                      marginTop: "0.25rem",
                    }}
                  >
                    Across {costSummary.application_costs.length} applications
                  </p>
                </Tile>
              )}

              {/* Cost trend */}
              {costTrend && costTrend.length > 0 && (
                <Tile style={{ marginBottom: "1.5rem" }}>
                  <p style={{ fontWeight: 600, marginBottom: "0.75rem" }}>Monthly Cost Trend</p>
                  <div
                    style={{
                      display: "flex",
                      alignItems: "flex-end",
                      gap: "0.5rem",
                      height: "100px",
                    }}
                  >
                    {(() => {
                      const maxAmount = Math.max(...costTrend.map((t) => t.amount), 1);
                      return costTrend.map((entry) => {
                        const heightPct = (entry.amount / maxAmount) * 100;
                        return (
                          <div
                            key={entry.month}
                            style={{
                              flex: 1,
                              display: "flex",
                              flexDirection: "column",
                              alignItems: "center",
                              height: "100%",
                              justifyContent: "flex-end",
                            }}
                          >
                            <span
                              style={{
                                fontSize: "0.625rem",
                                color: "var(--cds-text-secondary)",
                                marginBottom: "0.25rem",
                              }}
                            >
                              {formatCurrency(entry.amount)}
                            </span>
                            <div
                              style={{
                                width: "100%",
                                maxWidth: "60px",
                                height: `${Math.max(heightPct, 2)}%`,
                                background: "var(--cds-interactive)",
                                borderRadius: "2px 2px 0 0",
                                minHeight: "2px",
                              }}
                            />
                            <span
                              style={{
                                fontSize: "0.625rem",
                                color: "var(--cds-text-secondary)",
                                marginTop: "0.25rem",
                              }}
                            >
                              {entry.month}
                            </span>
                          </div>
                        );
                      });
                    })()}
                  </div>
                </Tile>
              )}

              {/* Cost Breakdown */}
              <div style={{ marginBottom: "1.5rem" }}>
                <CostBreakdown />
              </div>

              {/* Cost Recommendations */}
              <CostRecommendations />
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </>
  );
}
