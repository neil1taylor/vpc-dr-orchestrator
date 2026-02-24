import {
  Tag,
  Tile,
  StructuredListWrapper,
  StructuredListHead,
  StructuredListRow,
  StructuredListCell,
  StructuredListBody,
} from "@carbon/react";

interface BRSStatusData {
  application_id: string;
  application_name: string;
  brs_enabled: boolean;
  status: string;
  connector_id: string | null;
  policy_id: string | null;
  last_backup_at: string | null;
  backup_count: number;
}

interface BRSStatusProps {
  status: BRSStatusData;
}

function statusTag(status: string) {
  switch (status) {
    case "active":
      return <Tag type="green">Active</Tag>;
    case "pending":
      return <Tag type="blue">Pending</Tag>;
    case "error":
      return <Tag type="red">Error</Tag>;
    case "not_configured":
      return <Tag type="gray">Not Configured</Tag>;
    default:
      return <Tag type="gray">{status}</Tag>;
  }
}

export function BRSStatus({ status }: BRSStatusProps) {
  if (!status.brs_enabled) {
    return (
      <Tile>
        <h4>Backup and Recovery Service</h4>
        <p>BRS is not configured for this application.</p>
        {statusTag("not_configured")}
      </Tile>
    );
  }

  return (
    <Tile>
      <h4>Backup and Recovery Service</h4>
      <StructuredListWrapper isCondensed>
        <StructuredListHead>
          <StructuredListRow head>
            <StructuredListCell head>Property</StructuredListCell>
            <StructuredListCell head>Value</StructuredListCell>
          </StructuredListRow>
        </StructuredListHead>
        <StructuredListBody>
          <StructuredListRow>
            <StructuredListCell>Status</StructuredListCell>
            <StructuredListCell>{statusTag(status.status)}</StructuredListCell>
          </StructuredListRow>
          <StructuredListRow>
            <StructuredListCell>Connector</StructuredListCell>
            <StructuredListCell>
              {status.connector_id ?? "Not provisioned"}
            </StructuredListCell>
          </StructuredListRow>
          <StructuredListRow>
            <StructuredListCell>Policy</StructuredListCell>
            <StructuredListCell>
              {status.policy_id ?? "Not configured"}
            </StructuredListCell>
          </StructuredListRow>
          <StructuredListRow>
            <StructuredListCell>Last Backup</StructuredListCell>
            <StructuredListCell>
              {status.last_backup_at
                ? new Date(status.last_backup_at).toLocaleString()
                : "No backups yet"}
            </StructuredListCell>
          </StructuredListRow>
          <StructuredListRow>
            <StructuredListCell>Total Backups</StructuredListCell>
            <StructuredListCell>{status.backup_count}</StructuredListCell>
          </StructuredListRow>
        </StructuredListBody>
      </StructuredListWrapper>
    </Tile>
  );
}
