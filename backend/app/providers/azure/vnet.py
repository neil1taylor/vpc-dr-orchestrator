"""Azure VNet provider — ARM REST API operations via httpx with OAuth2 client credentials."""

import logging
import time

import httpx

logger = logging.getLogger(__name__)

API_VERSION_NETWORK = "2023-09-01"
API_VERSION_COMPUTE = "2023-09-01"


class AzureVNetProvider:
    """Azure Virtual Network and Compute API operations using direct REST calls.

    Authenticates via OAuth2 client credentials flow and calls the Azure
    Resource Manager (ARM) REST API.  No ``azure-sdk`` dependency required.
    """

    def __init__(
        self,
        subscription_id: str,
        tenant_id: str,
        client_id: str,
        client_secret: str,
    ):
        self.subscription_id = subscription_id
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self._token: str | None = None
        self._token_expires_at: float = 0
        self._http = httpx.AsyncClient(timeout=30.0)

    # -- Authentication --------------------------------------------------------

    async def _get_token(self) -> str:
        """Acquire an Azure AD access token via client credentials grant.

        Tokens are cached until 60 seconds before expiry.
        """
        now = time.time()
        if self._token and now < self._token_expires_at - 60:
            return self._token

        token_url = (
            f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        )
        resp = await self._http.post(
            token_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": "https://management.azure.com/.default",
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expires_at = now + data.get("expires_in", 3600)
        return self._token

    # -- Internal request helper -----------------------------------------------

    async def _arm_request(
        self,
        method: str,
        url: str,
        params: dict | None = None,
        json: dict | None = None,
    ) -> dict:
        """Make an authenticated ARM REST API request."""
        token = await self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        resp = await self._http.request(
            method, url, headers=headers, params=params, json=json
        )
        resp.raise_for_status()
        return resp.json()

    def _base_url(self, resource_group: str) -> str:
        return (
            f"https://management.azure.com/subscriptions/{self.subscription_id}"
            f"/resourceGroups/{resource_group}"
        )

    # -- VNet operations -------------------------------------------------------

    async def list_vnets(self, resource_group: str) -> list[dict]:
        """List all virtual networks in a resource group.

        GET /subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.Network/virtualNetworks
        """
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Network/virtualNetworks"
        )
        data = await self._arm_request(
            "GET", url, params={"api-version": API_VERSION_NETWORK}
        )
        results = data.get("value", [])
        logger.info(
            "Listed %d VNets in resource group %s", len(results), resource_group
        )
        return results

    async def list_subnets(self, resource_group: str, vnet_name: str) -> list[dict]:
        """List all subnets within a virtual network.

        GET .../virtualNetworks/{vnet}/subnets
        """
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Network/virtualNetworks/{vnet_name}/subnets"
        )
        data = await self._arm_request(
            "GET", url, params={"api-version": API_VERSION_NETWORK}
        )
        results = data.get("value", [])
        logger.info(
            "Listed %d subnets in VNet %s/%s",
            len(results),
            resource_group,
            vnet_name,
        )
        return results

    # -- Compute operations ----------------------------------------------------

    async def list_vms(self, resource_group: str) -> list[dict]:
        """List all virtual machines in a resource group.

        GET .../providers/Microsoft.Compute/virtualMachines
        """
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Compute/virtualMachines"
        )
        data = await self._arm_request(
            "GET", url, params={"api-version": API_VERSION_COMPUTE}
        )
        results = data.get("value", [])
        logger.info(
            "Listed %d VMs in resource group %s", len(results), resource_group
        )
        return results

    # -- Network Security Groups -----------------------------------------------

    async def list_nsgs(self, resource_group: str) -> list[dict]:
        """List all network security groups in a resource group.

        GET .../providers/Microsoft.Network/networkSecurityGroups
        """
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Network/networkSecurityGroups"
        )
        data = await self._arm_request(
            "GET", url, params={"api-version": API_VERSION_NETWORK}
        )
        results = data.get("value", [])
        logger.info(
            "Listed %d NSGs in resource group %s", len(results), resource_group
        )
        return results

    # -- Disk operations -------------------------------------------------------

    async def list_disks(self, resource_group: str) -> list[dict]:
        """List all managed disks in a resource group.

        GET .../providers/Microsoft.Compute/disks
        """
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Compute/disks"
        )
        data = await self._arm_request(
            "GET", url, params={"api-version": API_VERSION_COMPUTE}
        )
        results = data.get("value", [])
        logger.info(
            "Listed %d disks in resource group %s", len(results), resource_group
        )
        return results

    async def create_snapshot(
        self, resource_group: str, disk_name: str
    ) -> dict:
        """Create a snapshot from a managed disk.

        PUT .../providers/Microsoft.Compute/snapshots/{snapshotName}
        """
        snapshot_name = f"dr-snap-{disk_name}"
        url = (
            f"{self._base_url(resource_group)}"
            f"/providers/Microsoft.Compute/snapshots/{snapshot_name}"
        )

        # Resolve the disk resource ID for the creation source
        disk_id = (
            f"/subscriptions/{self.subscription_id}"
            f"/resourceGroups/{resource_group}"
            f"/providers/Microsoft.Compute/disks/{disk_name}"
        )

        body = {
            "location": "",  # Will be set by the caller or inferred from disk
            "properties": {
                "creationData": {
                    "createOption": "Copy",
                    "sourceResourceId": disk_id,
                }
            },
        }

        data = await self._arm_request(
            "PUT",
            url,
            params={"api-version": API_VERSION_COMPUTE},
            json=body,
        )
        logger.info(
            "Created snapshot %s from disk %s in resource group %s",
            snapshot_name,
            disk_name,
            resource_group,
        )
        return data

    # -- Cleanup ---------------------------------------------------------------

    async def close(self) -> None:
        await self._http.aclose()
