"""IBM Cloud VPC API operations with pagination support."""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

API_VERSION = "2024-06-01"
GENERATION = "2"


class VPCProvider:
    """IBM Cloud VPC API operations."""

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
            # Find the collection key (first list-valued key)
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

    async def list_vpcs(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/vpcs"
        return await self._paginate("GET", url, self._params())

    async def list_instances(self, region: str, vpc_id: str | None = None) -> list[dict]:
        url = f"{self._base_url(region)}/instances"
        params = self._params(**{"vpc.id": vpc_id} if vpc_id else {})
        return await self._paginate("GET", url, params)

    async def list_subnets(self, region: str, vpc_id: str | None = None) -> list[dict]:
        url = f"{self._base_url(region)}/subnets"
        params = self._params()
        results = await self._paginate("GET", url, params)
        if vpc_id:
            results = [s for s in results if s.get("vpc", {}).get("id") == vpc_id]
        return results

    async def list_volumes(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/volumes"
        return await self._paginate("GET", url, self._params())

    async def list_security_groups(self, region: str, vpc_id: str | None = None) -> list[dict]:
        url = f"{self._base_url(region)}/security_groups"
        params = self._params(**{"vpc.id": vpc_id} if vpc_id else {})
        return await self._paginate("GET", url, params)

    async def create_snapshot(self, volume_id: str) -> dict:
        url = f"{self._base_url(self.client.region)}/snapshots"
        return await self.client.request(
            "POST",
            url,
            params=self._params(),
            json={"source_volume": {"id": volume_id}, "name": f"dr-snap-{volume_id[:8]}"},
        )

    async def list_snapshots(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/snapshots"
        return await self._paginate("GET", url, self._params())

    async def get_snapshot(self, snapshot_id: str, region: str | None = None) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/snapshots/{snapshot_id}"
        return await self.client.request("GET", url, params=self._params())

    async def copy_snapshot_cross_region(
        self, snapshot_id: str, target_region: str
    ) -> dict:
        """Copy a snapshot to a target region using cross-region snapshot copy."""
        # Get source snapshot to get its CRN
        source = await self.get_snapshot(snapshot_id)
        source_crn = source.get("crn", "")

        # Create snapshot copy in target region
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

    async def list_load_balancers(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/load_balancers"
        return await self._paginate("GET", url, self._params())

    async def list_vpn_gateways(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/vpn_gateways"
        return await self._paginate("GET", url, self._params())

    async def list_floating_ips(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/floating_ips"
        return await self._paginate("GET", url, self._params())

    async def list_network_acls(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/network_acls"
        return await self._paginate("GET", url, self._params())

    async def list_public_gateways(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/public_gateways"
        return await self._paginate("GET", url, self._params())

    async def list_routing_tables(self, region: str, vpc_id: str) -> list[dict]:
        url = f"{self._base_url(region)}/vpcs/{vpc_id}/routing_tables"
        return await self._paginate("GET", url, self._params())

    async def list_placement_groups(self, region: str) -> list[dict]:
        url = f"{self._base_url(region)}/placement_groups"
        return await self._paginate("GET", url, self._params())

    async def delete_snapshot(self, snapshot_id: str, region: str | None = None) -> None:
        r = region or self.client.region
        url = f"{self._base_url(r)}/snapshots/{snapshot_id}"
        await self.client.request("DELETE", url, params=self._params())

    async def create_volume_from_snapshot(
        self, snapshot_id: str, name: str, zone: str, region: str | None = None
    ) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/volumes"
        return await self.client.request(
            "POST",
            url,
            params=self._params(),
            json={
                "name": name,
                "profile": {"name": "general-purpose"},
                "zone": {"name": zone},
                "capacity": 100,
                "source_snapshot": {"id": snapshot_id},
            },
        )

    async def get_volume(self, volume_id: str, region: str | None = None) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/volumes/{volume_id}"
        return await self.client.request("GET", url, params=self._params())

    async def create_instance(
        self,
        name: str,
        profile: str,
        vpc_id: str,
        zone: str,
        subnet_id: str,
        boot_volume_id: str,
        security_group_ids: list[str] | None = None,
        region: str | None = None,
    ) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/instances"
        body: dict = {
            "name": name,
            "profile": {"name": profile},
            "vpc": {"id": vpc_id},
            "zone": {"name": zone},
            "primary_network_interface": {
                "subnet": {"id": subnet_id},
            },
            "boot_volume_attachment": {
                "volume": {"id": boot_volume_id},
            },
        }
        if security_group_ids:
            body["primary_network_interface"]["security_groups"] = [
                {"id": sg_id} for sg_id in security_group_ids
            ]
        return await self.client.request("POST", url, params=self._params(), json=body)

    async def get_instance(self, instance_id: str, region: str | None = None) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/instances/{instance_id}"
        return await self.client.request("GET", url, params=self._params())

    async def start_instance(self, instance_id: str, region: str | None = None) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/instances/{instance_id}/actions"
        return await self.client.request(
            "POST", url, params=self._params(), json={"type": "start"}
        )

    async def stop_instance(self, instance_id: str, region: str | None = None) -> dict:
        r = region or self.client.region
        url = f"{self._base_url(r)}/instances/{instance_id}/actions"
        return await self.client.request(
            "POST", url, params=self._params(), json={"type": "stop"}
        )
