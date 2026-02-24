"""IBM Cloud Kubernetes Service (IKS/ROKS) provider.

Provides access to the IBM Cloud Kubernetes API for cluster discovery,
kubeconfig retrieval, worker pool management, and PVC listing.
"""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

# IBM Cloud Kubernetes Service API base
IKS_API_BASE = "https://containers.cloud.ibm.com"


class IBMCloudK8sProvider:
    """IBM Cloud Kubernetes Service operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client

    # -- Cluster operations ----------------------------------------------------

    async def list_clusters(self, region: str) -> list[dict]:
        """List all IKS/ROKS clusters in the given region.

        GET /v2/vpc/getClusters

        Parameters
        ----------
        region:
            IBM Cloud region (e.g. ``"us-south"``).

        Returns
        -------
        list[dict]
            List of cluster summary objects.
        """
        url = f"{IKS_API_BASE}/v2/vpc/getClusters"
        params = {"provider": "vpc-gen2"}
        data = await self.client.request(
            "GET",
            url,
            params=params,
            headers={"X-Region": region},
        )
        # API returns a list directly, or a dict with a collection key
        if isinstance(data, list):
            return data
        return data.get("clusters", data.get("items", []))

    async def get_cluster(self, cluster_id: str) -> dict:
        """Get details for a specific cluster.

        GET /v2/vpc/getCluster

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.

        Returns
        -------
        dict
            Cluster detail object.
        """
        url = f"{IKS_API_BASE}/v2/vpc/getCluster"
        params = {"cluster": cluster_id}
        return await self.client.request("GET", url, params=params)

    async def get_cluster_config(self, cluster_id: str) -> dict:
        """Download kubeconfig for a cluster.

        POST /v2/getKubeconfig

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.

        Returns
        -------
        dict
            Response containing the kubeconfig YAML content.
        """
        url = f"{IKS_API_BASE}/v2/getKubeconfig"
        return await self.client.request(
            "POST",
            url,
            json={"cluster": cluster_id},
        )

    # -- Worker pool operations ------------------------------------------------

    async def list_worker_pools(self, cluster_id: str) -> list[dict]:
        """List worker pools for a cluster.

        GET /v2/vpc/getWorkerPools

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.

        Returns
        -------
        list[dict]
            List of worker pool objects.
        """
        url = f"{IKS_API_BASE}/v2/vpc/getWorkerPools"
        params = {"cluster": cluster_id}
        data = await self.client.request("GET", url, params=params)
        if isinstance(data, list):
            return data
        return data.get("workerPools", data.get("items", []))

    # -- Kubernetes resource operations ----------------------------------------

    async def list_pvcs(self, cluster_id: str) -> list[dict]:
        """List persistent volume claims for a cluster.

        This retrieves PVC information through the IBM Cloud API, which
        provides storage volume details for the cluster's persistent claims.

        GET /v2/storage/getPVCs

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.

        Returns
        -------
        list[dict]
            List of PVC objects with name, namespace, status, volume, and
            storage class information.
        """
        url = f"{IKS_API_BASE}/v2/storage/getPVCs"
        params = {"cluster": cluster_id}
        data = await self.client.request("GET", url, params=params)
        if isinstance(data, list):
            return data
        return data.get("pvcs", data.get("items", []))
