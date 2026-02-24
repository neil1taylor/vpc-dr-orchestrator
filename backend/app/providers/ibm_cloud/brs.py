"""IBM Cloud Backup and Recovery Service (BRS) provider.

This module provides structured access to the IBM Cloud BRS API for
creating connectors, managing backup policies, listing backups, and
initiating granular restores.
"""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

BRS_API_BASE = "https://api.{region}.backup-recovery.cloud.ibm.com/v1"


class BRSProvider:
    """IBM Cloud Backup and Recovery Service operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client

    def _base_url(self, region: str) -> str:
        return BRS_API_BASE.format(region=region)

    # -- Connectors ------------------------------------------------------------

    async def create_connector(
        self,
        name: str,
        region: str,
        client: IBMCloudClient | None = None,
    ) -> dict:
        """Register a BRS connector (data-mover agent) in the target region.

        POST /v1/connectors

        Returns
        -------
        dict
            ``{"id": "<connector-id>", "name": "<name>", "status": "pending"}``
        """
        _client = client or self.client
        url = f"{self._base_url(region)}/connectors"
        data = await _client.request("POST", url, json={"name": name})
        return {
            "id": data.get("id", ""),
            "name": data.get("name", name),
            "status": data.get("status", "pending"),
        }

    # -- Policies --------------------------------------------------------------

    async def create_policy(
        self,
        connector_id: str,
        schedule: str,
        retention_days: int,
        client: IBMCloudClient | None = None,
    ) -> dict:
        """Create a backup policy for the given connector.

        POST /v1/policies

        Parameters
        ----------
        connector_id:
            The BRS connector to associate the policy with.
        schedule:
            Cron-style schedule expression (e.g. ``"0 */4 * * *"``).
        retention_days:
            Number of days to retain backups.

        Returns
        -------
        dict
            ``{"id": "<policy-id>", "connector_id": ..., "schedule": ..., "retention_days": ...}``
        """
        _client = client or self.client
        url = f"{self._base_url(self.client.region)}/policies"
        payload = {
            "connector_id": connector_id,
            "schedule": schedule,
            "retention_days": retention_days,
        }
        data = await _client.request("POST", url, json=payload)
        return {
            "id": data.get("id", ""),
            "connector_id": data.get("connector_id", connector_id),
            "schedule": data.get("schedule", schedule),
            "retention_days": data.get("retention_days", retention_days),
        }

    # -- Backups ---------------------------------------------------------------

    async def list_backups(
        self,
        connector_id: str,
        client: IBMCloudClient | None = None,
    ) -> list[dict]:
        """List backups for a connector.

        GET /v1/backups?connector_id=<connector_id>

        Returns
        -------
        list[dict]
            List of backup summary objects.
        """
        _client = client or self.client
        url = f"{self._base_url(self.client.region)}/backups"
        params = {"connector_id": connector_id}
        data = await _client.request("GET", url, params=params)
        return data.get("backups", [])

    # -- Restore ---------------------------------------------------------------

    async def restore_backup(
        self,
        backup_id: str,
        target_config: dict,
        client: IBMCloudClient | None = None,
    ) -> dict:
        """Initiate a granular restore from a BRS backup.

        POST /v1/restores

        Parameters
        ----------
        backup_id:
            The backup to restore from.
        target_config:
            Target restore configuration (e.g. target VSI, volumes, paths).

        Returns
        -------
        dict
            ``{"id": "<restore-id>", "backup_id": ..., "status": "pending"}``
        """
        _client = client or self.client
        url = f"{self._base_url(self.client.region)}/restores"
        payload = {
            "backup_id": backup_id,
            "target": target_config,
        }
        data = await _client.request("POST", url, json=payload)
        return {
            "id": data.get("id", ""),
            "backup_id": data.get("backup_id", backup_id),
            "status": data.get("status", "pending"),
        }
