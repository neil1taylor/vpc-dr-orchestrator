"""IBM Cloud VPC File Storage (file shares) provider.

Provides access to the VPC File Storage API for managing file shares,
mount targets, replication, and failover operations.
"""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

API_VERSION = "2024-06-01"
GENERATION = "2"


class IBMCloudFileStorageProvider:
    """IBM Cloud VPC File Storage operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client

    def _base_url(self, region: str) -> str:
        return f"https://{region}.iaas.cloud.ibm.com/v1"

    def _params(self, **extra: str) -> dict:
        p = {"version": API_VERSION, "generation": GENERATION}
        p.update({k: v for k, v in extra.items() if v is not None})
        return p

    async def _paginate(self, method: str, url: str, params: dict) -> list[dict]:
        """Follow IBM Cloud API next.href pagination links."""
        results: list[dict] = []
        while url:
            data = await self.client.request(method, url, params=params)
            key = next((k for k in data if isinstance(data.get(k), list)), None)
            if key:
                results.extend(data[key])
            next_link = data.get("next", {}).get("href")
            if next_link:
                url = next_link
                params = {}  # params are embedded in next.href
            else:
                url = ""
        return results

    # -- File share operations -------------------------------------------------

    async def list_shares(self, region: str) -> list[dict]:
        """List all VPC file shares in a region.

        GET /shares

        Parameters
        ----------
        region:
            IBM Cloud region (e.g. ``"us-south"``).

        Returns
        -------
        list[dict]
            List of file share objects.
        """
        url = f"{self._base_url(region)}/shares"
        return await self._paginate("GET", url, self._params())

    async def get_share(self, share_id: str, region: str | None = None) -> dict:
        """Get details for a specific file share.

        GET /shares/{id}

        Parameters
        ----------
        share_id:
            VPC file share ID.
        region:
            IBM Cloud region. Defaults to the client's configured region.

        Returns
        -------
        dict
            File share detail object.
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/shares/{share_id}"
        return await self.client.request("GET", url, params=self._params())

    async def list_share_targets(
        self, share_id: str, region: str | None = None
    ) -> list[dict]:
        """List mount targets for a file share.

        GET /shares/{share_id}/mount_targets

        Parameters
        ----------
        share_id:
            VPC file share ID.
        region:
            IBM Cloud region. Defaults to the client's configured region.

        Returns
        -------
        list[dict]
            List of mount target objects.
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/shares/{share_id}/mount_targets"
        return await self._paginate("GET", url, self._params())

    # -- Replication operations ------------------------------------------------

    async def create_replica(
        self,
        share_id: str,
        target_zone: str,
        target_profile: str,
        region: str | None = None,
    ) -> dict:
        """Create a replica for a file share.

        POST /shares with replica configuration referencing the source share.

        Parameters
        ----------
        share_id:
            Source file share ID to replicate.
        target_zone:
            Target availability zone for the replica (e.g. ``"us-east-1"``).
        target_profile:
            File share profile for the replica (e.g. ``"dp2"``).
        region:
            IBM Cloud region for the source share. Defaults to client region.

        Returns
        -------
        dict
            The newly created replica share object.
        """
        r = region or self.client.region

        # First get the source share to obtain its CRN
        source = await self.get_share(share_id, region=r)
        source_crn = source.get("crn", "")

        # Determine target region from target_zone (e.g. "us-east-1" -> "us-east")
        target_region = "-".join(target_zone.rsplit("-", 1)[0:1]) if target_zone else r
        # More robust: zone format is "region-N", so strip trailing "-N"
        parts = target_zone.rsplit("-", 1)
        target_region = parts[0] if len(parts) > 1 else r

        url = f"{self._base_url(target_region)}/shares"
        payload = {
            "name": f"dr-replica-{share_id[:8]}",
            "profile": {"name": target_profile},
            "zone": {"name": target_zone},
            "replica_share": {
                "source_share": {"crn": source_crn},
                "replication_cron_spec": "0 */1 * * *",  # hourly replication
            },
        }

        return await self.client.request(
            "POST", url, params=self._params(), json=payload
        )

    async def get_replication_status(
        self, share_id: str, region: str | None = None
    ) -> dict:
        """Get the replication status for a file share.

        Retrieves the share detail and extracts replication-related fields.

        Parameters
        ----------
        share_id:
            VPC file share ID (source or replica).
        region:
            IBM Cloud region. Defaults to the client's configured region.

        Returns
        -------
        dict
            Replication status including role, status, and last sync time.
        """
        share = await self.get_share(share_id, region=region)

        return {
            "share_id": share.get("id", share_id),
            "share_name": share.get("name", "unknown"),
            "replication_role": share.get("replication_role", "none"),
            "replication_status": share.get("replication_status", "none"),
            "replication_status_reasons": share.get("replication_status_reasons", []),
            "last_sync_at": share.get("latest_sync", {}).get("completed_at"),
            "replica_share": share.get("replica_share", {}),
            "source_share": share.get("source_share", {}),
        }

    async def failover_share(
        self, share_id: str, region: str | None = None
    ) -> dict:
        """Initiate failover for a replica file share.

        POST /shares/{id}/failover

        This promotes a replica share to the source role and demotes the
        former source to replica.

        Parameters
        ----------
        share_id:
            The replica file share ID to promote.
        region:
            IBM Cloud region. Defaults to the client's configured region.

        Returns
        -------
        dict
            Failover operation response.
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/shares/{share_id}/failover"
        return await self.client.request(
            "POST",
            url,
            params=self._params(),
            json={"fallback_policy": "fail"},
        )
