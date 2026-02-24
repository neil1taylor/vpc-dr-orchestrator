import { useState, useEffect, useCallback } from "react";
import {
  DataTable,
  Table,
  TableHead,
  TableRow,
  TableHeader,
  TableBody,
  TableCell,
  TableToolbar,
  TableToolbarContent,
  Button,
  Modal,
  TextInput,
  Select,
  SelectItem,
  Checkbox,
  Stack,
  Tag,
  InlineNotification,
} from "@carbon/react";
import { Add, Edit, TrashCan } from "@carbon/icons-react";
import apiClient from "../../api/client";

interface NotificationRule {
  id: string;
  name: string;
  event_type: string;
  channels: string[];
  severity_filter: string;
  enabled: boolean;
}

const EVENT_TYPES = [
  { value: "recovery_started", label: "Recovery Started" },
  { value: "recovery_completed", label: "Recovery Completed" },
  { value: "recovery_failed", label: "Recovery Failed" },
  { value: "rpo_violation", label: "RPO Violation" },
  { value: "drift_detected", label: "Drift Detected" },
  { value: "snapshot_failed", label: "Snapshot Failed" },
  { value: "agent_offline", label: "Agent Offline" },
  { value: "test_completed", label: "DR Test Completed" },
];

const CHANNELS = [
  { id: "email", label: "Email" },
  { id: "slack", label: "Slack" },
  { id: "pagerduty", label: "PagerDuty" },
];

const SEVERITY_OPTIONS = [
  { value: "all", label: "All severities" },
  { value: "critical", label: "Critical only" },
  { value: "error", label: "Error and above" },
  { value: "warning", label: "Warning and above" },
  { value: "info", label: "Info and above" },
];

const TABLE_HEADERS = [
  { key: "name", header: "Rule Name" },
  { key: "event_type", header: "Event Type" },
  { key: "channels", header: "Channels" },
  { key: "severity_filter", header: "Severity Filter" },
  { key: "actions", header: "" },
];

export function NotificationRules() {
  const [rules, setRules] = useState<NotificationRule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [editingRule, setEditingRule] = useState<NotificationRule | null>(null);
  const [deletingRuleId, setDeletingRuleId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Form state
  const [formName, setFormName] = useState("");
  const [formEventType, setFormEventType] = useState(EVENT_TYPES[0]?.value ?? "recovery_started");
  const [formChannels, setFormChannels] = useState<Set<string>>(new Set());
  const [formSeverity, setFormSeverity] = useState("all");

  const fetchRules = useCallback(async () => {
    setLoading(true);
    try {
      const response = await apiClient.get<NotificationRule[]>("/integrations/rules");
      setRules(response.data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load notification rules"
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchRules();
  }, [fetchRules]);

  const resetForm = () => {
    setFormName("");
    setFormEventType(EVENT_TYPES[0]?.value ?? "recovery_started");
    setFormChannels(new Set());
    setFormSeverity("all");
    setEditingRule(null);
  };

  const openAddModal = () => {
    resetForm();
    setModalOpen(true);
  };

  const openEditModal = (rule: NotificationRule) => {
    setEditingRule(rule);
    setFormName(rule.name);
    setFormEventType(rule.event_type);
    setFormChannels(new Set(rule.channels));
    setFormSeverity(rule.severity_filter);
    setModalOpen(true);
  };

  const openDeleteModal = (ruleId: string) => {
    setDeletingRuleId(ruleId);
    setDeleteModalOpen(true);
  };

  const toggleChannel = (channelId: string) => {
    setFormChannels((prev) => {
      const next = new Set(prev);
      if (next.has(channelId)) next.delete(channelId);
      else next.add(channelId);
      return next;
    });
  };

  const handleSaveRule = async () => {
    setSaving(true);
    setError(null);

    try {
      const payload = {
        name: formName,
        event_type: formEventType,
        channels: Array.from(formChannels),
        severity_filter: formSeverity,
        enabled: true,
      };

      if (editingRule) {
        await apiClient.put(`/integrations/rules/${editingRule.id}`, payload);
      } else {
        await apiClient.post("/integrations/rules", payload);
      }

      setModalOpen(false);
      resetForm();
      await fetchRules();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to save notification rule"
      );
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteRule = async () => {
    if (!deletingRuleId) return;

    try {
      await apiClient.delete(`/integrations/rules/${deletingRuleId}`);
      setDeleteModalOpen(false);
      setDeletingRuleId(null);
      await fetchRules();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to delete notification rule"
      );
    }
  };

  const eventLabel = (value: string) =>
    EVENT_TYPES.find((e) => e.value === value)?.label ?? value;

  const severityLabel = (value: string) =>
    SEVERITY_OPTIONS.find((s) => s.value === value)?.label ?? value;

  const channelTagType = (channel: string): "blue" | "purple" | "green" => {
    switch (channel) {
      case "slack": return "purple";
      case "pagerduty": return "green";
      default: return "blue";
    }
  };

  const isFormValid = formName.trim().length > 0 && formChannels.size > 0;

  const rows = rules.map((rule) => ({
    id: rule.id,
    name: rule.name,
    event_type: eventLabel(rule.event_type),
    channels: (
      <div style={{ display: "flex", gap: "0.25rem", flexWrap: "wrap" }}>
        {rule.channels.map((ch) => (
          <Tag key={ch} type={channelTagType(ch)} size="sm">
            {ch}
          </Tag>
        ))}
      </div>
    ),
    severity_filter: severityLabel(rule.severity_filter),
    actions: (
      <div style={{ display: "flex", gap: "0.5rem", justifyContent: "flex-end" }}>
        <Button
          kind="ghost"
          size="sm"
          renderIcon={Edit}
          iconDescription="Edit rule"
          hasIconOnly
          onClick={() => openEditModal(rule)}
        />
        <Button
          kind="ghost"
          size="sm"
          renderIcon={TrashCan}
          iconDescription="Delete rule"
          hasIconOnly
          onClick={() => openDeleteModal(rule.id)}
        />
      </div>
    ),
  }));

  return (
    <div>
      <h4 style={{ marginBottom: "1rem" }}>Notification Rules</h4>
      <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
        Configure which events trigger notifications and how they are delivered.
      </p>

      {error && (
        <InlineNotification
          kind="error"
          title="Error"
          subtitle={error}
          lowContrast
          style={{ marginBottom: "1rem" }}
          onCloseButtonClick={() => setError(null)}
        />
      )}

      <DataTable rows={rows} headers={TABLE_HEADERS}>
        {({ rows: tableRows, headers, getHeaderProps, getRowProps, getTableProps }) => (
          <div>
            <TableToolbar>
              <TableToolbarContent>
                <Button renderIcon={Add} onClick={openAddModal} size="sm">
                  Add Rule
                </Button>
              </TableToolbarContent>
            </TableToolbar>
            <Table {...getTableProps()}>
              <TableHead>
                <TableRow>
                  {headers.map((header) => (
                    <TableHeader {...getHeaderProps({ header })} key={header.key}>
                      {header.header}
                    </TableHeader>
                  ))}
                </TableRow>
              </TableHead>
              <TableBody>
                {loading ? (
                  <TableRow>
                    <TableCell colSpan={headers.length}>Loading rules...</TableCell>
                  </TableRow>
                ) : tableRows.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={headers.length}>
                      No notification rules configured. Click "Add Rule" to create one.
                    </TableCell>
                  </TableRow>
                ) : (
                  tableRows.map((row) => (
                    <TableRow {...getRowProps({ row })} key={row.id}>
                      {row.cells.map((cell) => (
                        <TableCell key={cell.id}>{cell.value}</TableCell>
                      ))}
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        )}
      </DataTable>

      {/* Add/Edit Modal */}
      <Modal
        open={modalOpen}
        modalHeading={editingRule ? "Edit Notification Rule" : "Add Notification Rule"}
        primaryButtonText={saving ? "Saving..." : "Save"}
        secondaryButtonText="Cancel"
        primaryButtonDisabled={!isFormValid || saving}
        onRequestSubmit={handleSaveRule}
        onRequestClose={() => {
          setModalOpen(false);
          resetForm();
        }}
      >
        <Stack gap={6}>
          <TextInput
            id="rule-name"
            labelText="Rule name"
            placeholder="e.g., Critical recovery alerts"
            value={formName}
            onChange={(e) => setFormName(e.target.value)}
          />

          <Select
            id="rule-event-type"
            labelText="Event type"
            value={formEventType}
            onChange={(e) => setFormEventType(e.target.value)}
          >
            {EVENT_TYPES.map((evt) => (
              <SelectItem key={evt.value} value={evt.value} text={evt.label} />
            ))}
          </Select>

          <div>
            <p style={{ fontWeight: 600, marginBottom: "0.5rem", fontSize: "0.75rem" }}>
              Notification channels
            </p>
            {CHANNELS.map((ch) => (
              <Checkbox
                key={ch.id}
                id={`channel-${ch.id}`}
                labelText={ch.label}
                checked={formChannels.has(ch.id)}
                onChange={() => toggleChannel(ch.id)}
              />
            ))}
          </div>

          <Select
            id="rule-severity"
            labelText="Severity filter"
            value={formSeverity}
            onChange={(e) => setFormSeverity(e.target.value)}
          >
            {SEVERITY_OPTIONS.map((opt) => (
              <SelectItem key={opt.value} value={opt.value} text={opt.label} />
            ))}
          </Select>
        </Stack>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={deleteModalOpen}
        danger
        modalHeading="Delete Notification Rule"
        primaryButtonText="Delete"
        secondaryButtonText="Cancel"
        onRequestSubmit={handleDeleteRule}
        onRequestClose={() => {
          setDeleteModalOpen(false);
          setDeletingRuleId(null);
        }}
      >
        <p>
          Are you sure you want to delete this notification rule? This action cannot be undone.
        </p>
      </Modal>
    </div>
  );
}
