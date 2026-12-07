import { useState } from "react";
import {
  Button,
  TextInput,
  PasswordInput,
  Grid,
  Column,
  Tile,
  InlineLoading,
  InlineNotification,
  Tag,
  Tabs,
  TabList,
  Tab,
  TabPanels,
  TabPanel,
} from "@carbon/react";
import { Add, Checkmark, TrashCan, Email } from "@carbon/icons-react";
import { PageHeader } from "../components/common/PageHeader";
import { SlackSetup } from "../components/settings/SlackSetup";
import { PagerDutySetup } from "../components/settings/PagerDutySetup";
import { NotificationRules } from "../components/settings/NotificationRules";
import { APIKeyManagement } from "../components/settings/APIKeyManagement";
import { useAccounts, useConnectAccount } from "../hooks/useSettings";
import apiClient from "../api/client";

export default function SettingsPage() {
  const { data: accounts, isLoading } = useAccounts();
  const connectMutation = useConnectAccount();

  const [name, setName] = useState("");
  const [accountId, setAccountId] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [showForm, setShowForm] = useState(false);

  // Notification settings
  const [selectedAccountId, setSelectedAccountId] = useState<string | null>(null);
  const [notifEmails, setNotifEmails] = useState<string[]>([]);
  const [newEmail, setNewEmail] = useState("");
  const [notifLoading, setNotifLoading] = useState(false);
  const [testEmailStatus, setTestEmailStatus] = useState<string | null>(null);

  const handleSubmit = () => {
    connectMutation.mutate(
      { name, ibm_cloud_account_id: accountId, api_key: apiKey },
      {
        onSuccess: () => {
          setName("");
          setAccountId("");
          setApiKey("");
          setShowForm(false);
        },
      },
    );
  };

  const loadNotifConfig = async (acctId: string) => {
    setSelectedAccountId(acctId);
    setNotifLoading(true);
    try {
      const resp = await apiClient.get(`/settings/notifications/${acctId}`);
      setNotifEmails(resp.data.emails || []);
    } catch {
      setNotifEmails([]);
    } finally {
      setNotifLoading(false);
    }
  };

  const saveNotifConfig = async () => {
    if (!selectedAccountId) return;
    setNotifLoading(true);
    try {
      await apiClient.put(`/settings/notifications/${selectedAccountId}`, { emails: notifEmails });
    } finally {
      setNotifLoading(false);
    }
  };

  const addEmail = () => {
    if (newEmail && !notifEmails.includes(newEmail)) {
      setNotifEmails([...notifEmails, newEmail]);
      setNewEmail("");
    }
  };

  const removeEmail = (email: string) => {
    setNotifEmails(notifEmails.filter((e) => e !== email));
  };

  const sendTestEmail = async () => {
    if (!newEmail && notifEmails.length === 0) return;
    const target = notifEmails[0] || newEmail;
    setTestEmailStatus("sending");
    try {
      const resp = await apiClient.post("/settings/notifications/test", { email: target });
      setTestEmailStatus(resp.data.status === "sent" ? "sent" : "failed");
    } catch {
      setTestEmailStatus("failed");
    }
  };

  return (
    <>
      <PageHeader
        title="Settings"
        subtitle="Account connections, notifications, and team"
        actions={
          !showForm ? (
            <Button renderIcon={Add} onClick={() => setShowForm(true)}>
              Connect Account
            </Button>
          ) : undefined
        }
      />

      {connectMutation.isError && (
        <InlineNotification
          kind="error"
          title="Error"
          subtitle={(connectMutation.error as Error)?.message || "Failed to connect account"}
          lowContrast
          style={{ marginBottom: "1rem" }}
        />
      )}

      {showForm && (
        <Tile style={{ marginBottom: "2rem", padding: "1.5rem" }}>
          <h4 style={{ marginBottom: "1rem" }}>Connect IBM Cloud Account</h4>
          <Grid narrow>
            <Column lg={5} md={4} sm={4}>
              <TextInput
                id="account-name"
                labelText="Account name"
                placeholder="e.g. Production"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
            </Column>
            <Column lg={5} md={4} sm={4}>
              <TextInput
                id="ibm-account-id"
                labelText="IBM Cloud account ID"
                placeholder="e.g. a1b2c3d4e5f6"
                value={accountId}
                onChange={(e) => setAccountId(e.target.value)}
              />
            </Column>
            <Column lg={5} md={4} sm={4}>
              <PasswordInput
                id="api-key"
                labelText="API key"
                placeholder="Enter API key"
                value={apiKey}
                onChange={(e: React.ChangeEvent<HTMLInputElement>) => setApiKey(e.target.value)}
              />
            </Column>
          </Grid>
          <div style={{ marginTop: "1rem", display: "flex", gap: "0.5rem" }}>
            <Button
              kind="primary"
              onClick={handleSubmit}
              disabled={!name || !accountId || !apiKey || connectMutation.isPending}
            >
              {connectMutation.isPending ? "Connecting..." : "Connect"}
            </Button>
            <Button kind="secondary" onClick={() => setShowForm(false)}>
              Cancel
            </Button>
          </div>
        </Tile>
      )}

      <h3 style={{ marginBottom: "1rem" }}>Connected Accounts</h3>

      {isLoading && <InlineLoading description="Loading accounts..." />}

      {accounts && accounts.length === 0 && (
        <p style={{ color: "var(--cds-text-secondary)" }}>
          No accounts connected yet. Click "Connect Account" to get started.
        </p>
      )}

      {accounts && accounts.length > 0 && (
        <Grid narrow>
          {accounts.map((acct) => (
            <Column key={acct.id} lg={5} md={4} sm={4}>
              <Tile
                style={{ marginBottom: "1rem", cursor: "pointer" }}
                onClick={() => loadNotifConfig(acct.id)}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: "0.5rem",
                    marginBottom: "0.5rem",
                  }}
                >
                  <Checkmark size={16} style={{ color: "var(--cds-support-success)" }} />
                  <strong>{acct.name}</strong>
                  {selectedAccountId === acct.id && (
                    <Tag type="blue" size="sm">
                      Selected
                    </Tag>
                  )}
                </div>
                <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                  {acct.ibm_cloud_account_id}
                </p>
              </Tile>
            </Column>
          ))}
        </Grid>
      )}

      {/* Notification Settings */}
      {selectedAccountId && (
        <div style={{ marginTop: "2rem" }}>
          <h3 style={{ marginBottom: "1rem" }}>Notification Settings</h3>
          {notifLoading && <InlineLoading description="Loading notification settings..." />}

          <Tile style={{ padding: "1.5rem" }}>
            <h4 style={{ marginBottom: "1rem" }}>Email Recipients</h4>
            <p
              style={{
                color: "var(--cds-text-secondary)",
                fontSize: "0.875rem",
                marginBottom: "1rem",
              }}
            >
              Add email addresses to receive DR alerts and recovery notifications.
            </p>

            {notifEmails.map((email) => (
              <div
                key={email}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "0.5rem",
                  marginBottom: "0.25rem",
                }}
              >
                <Email size={16} />
                <span>{email}</span>
                <Button
                  kind="ghost"
                  size="sm"
                  hasIconOnly
                  renderIcon={TrashCan}
                  iconDescription="Remove"
                  onClick={() => removeEmail(email)}
                />
              </div>
            ))}

            <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.5rem" }}>
              <TextInput
                id="new-email"
                labelText=""
                placeholder="email@example.com"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                size="sm"
                style={{ flex: 1 }}
              />
              <Button kind="tertiary" size="sm" onClick={addEmail} disabled={!newEmail}>
                Add
              </Button>
            </div>

            <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem" }}>
              <Button size="sm" onClick={saveNotifConfig} disabled={notifLoading}>
                Save Settings
              </Button>
              <Button
                kind="tertiary"
                size="sm"
                onClick={sendTestEmail}
                disabled={notifEmails.length === 0}
              >
                Send Test Email
              </Button>
            </div>

            {testEmailStatus === "sent" && (
              <InlineNotification
                kind="success"
                title="Test email sent"
                lowContrast
                style={{ marginTop: "0.5rem" }}
              />
            )}
            {testEmailStatus === "failed" && (
              <InlineNotification
                kind="error"
                title="Test email failed"
                subtitle="Check SMTP configuration"
                lowContrast
                style={{ marginTop: "0.5rem" }}
              />
            )}
          </Tile>
        </div>
      )}

      {/* Integrations */}
      <div style={{ marginTop: "2rem" }}>
        <h3 style={{ marginBottom: "1rem" }}>Integrations</h3>
        <Tabs>
          <TabList aria-label="Integration tabs">
            <Tab>Slack</Tab>
            <Tab>PagerDuty</Tab>
            <Tab>Notification Rules</Tab>
            <Tab>API Keys</Tab>
          </TabList>
          <TabPanels>
            <TabPanel>
              <SlackSetup />
            </TabPanel>
            <TabPanel>
              <PagerDutySetup />
            </TabPanel>
            <TabPanel>
              <NotificationRules />
            </TabPanel>
            <TabPanel>
              <APIKeyManagement />
            </TabPanel>
          </TabPanels>
        </Tabs>
      </div>
    </>
  );
}
