"""IBM Cloud Block Storage Snapshot operations."""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

API_VERSION = "2024-06-01"
GENERATION = "2"


class SnapshotProvider:
    """IBM Cloud Block Storage Snapshot operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client

    def _base_url(self, region: str) -> str:
        return f"https://{region}.iaas.cloud.ibm.com/v1"

    def _params(self, **extra: str) -> dict:
        p = {"version": API_VERSION, "generation": GENERATION}
        p.update({k: v for k, v in extra.items() if v is not None})
        return p

    async def _paginate(self, url: str, params: dict) -> list[dict]:
        results: list[dict] = []
        while url:
            data = await self.client.request("GET", url, params=params)
            key = next((k for k in data if isinstance(data.get(k), list)), None)
            if key:
                results.extend(data[key])
            next_link = data.get("next", {}).get("href")
            if next_link:
                url = next_link
                params = {}
            else:
                url = ""
        return results

    async def create_snapshot(self, volume_id: str, region: str | None = None) -> dict:
        """Create a snapshot of a block storage volume.

        POST /v1/snapshots
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/snapshots"
        return await self.client.request(
            "POST",
            url,
            params=self._params(),
            json={
                "source_volume": {"id": volume_id},
                "name": f"dr-snap-{volume_id[:8]}",
            },
        )

    async def list_snapshots(
        self,
        region: str,
        source_volume_id: str | None = None,
    ) -> list[dict]:
        """List all snapshots in a region, optionally filtered by source volume.

        GET /v1/snapshots with pagination
        """
        url = f"{self._base_url(region)}/snapshots"
        params = self._params()
        if source_volume_id:
            params["source_volume.id"] = source_volume_id
        return await self._paginate(url, params)

    async def get_snapshot(self, snapshot_id: str, region: str | None = None) -> dict:
        """Get details of a specific snapshot.

        GET /v1/snapshots/{id}
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/snapshots/{snapshot_id}"
        return await self.client.request("GET", url, params=self._params())

    async def delete_snapshot(self, snapshot_id: str, region: str | None = None) -> None:
        """Delete a snapshot.

        DELETE /v1/snapshots/{id}
        """
        r = region or self.client.region
        url = f"{self._base_url(r)}/snapshots/{snapshot_id}"
        await self.client.request("DELETE", url, params=self._params())

    async def copy_snapshot_cross_region(
        self,
        snapshot_id: str,
        target_region: str,
        source_region: str | None = None,
    ) -> dict:
        """Copy a snapshot to a target region using CRN-based cross-region reference.

        Creates a new snapshot in target_region referencing the source snapshot CRN.
        POST /v1/snapshots (in target region) with source_snapshot.crn
        """
        src_region = source_region or self.client.region

        # Get source snapshot to obtain CRN
        source = await self.get_snapshot(snapshot_id, region=src_region)
        source_crn = source["crn"]

        # Create copy in target region
        url = f"{self._base_url(target_region)}/snapshots"
        return await self.client.request(
            "POST",
            url,
            params=self._params(),
            json={
                "source_snapshot": {"crn": source_crn},
                "name": f"dr-copy-{snapshot_id[:8]}-to-{target_region}",
            },
        )
