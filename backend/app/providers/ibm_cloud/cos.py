"""IBM Cloud Object Storage (COS) provider.

Provides access to IBM Cloud Object Storage for uploading and downloading
configuration backups, report artifacts, and Terraform state files.
"""

import logging

from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

COS_API_BASE = "https://s3.{region}.cloud-object-storage.appdomain.cloud"


class COSProvider:
    """IBM Cloud Object Storage operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client

    def _base_url(self, region: str | None = None) -> str:
        return COS_API_BASE.format(region=region or self.client.region)

    async def upload_object(self, bucket: str, key: str, data: bytes) -> dict:
        """Upload an object to a COS bucket.

        PUT /{bucket}/{key}

        Parameters
        ----------
        bucket:
            The target COS bucket name.
        key:
            The object key (path) within the bucket.
        data:
            The raw bytes to upload.

        Returns
        -------
        dict
            ``{"bucket": ..., "key": ..., "size": ..., "status": "uploaded"}``
        """
        url = f"{self._base_url()}/{bucket}/{key}"
        await self.client.request(
            "PUT",
            url,
            content=data,
            headers={"Content-Type": "application/octet-stream"},
        )
        return {
            "bucket": bucket,
            "key": key,
            "size": len(data),
            "status": "uploaded",
        }

    async def download_object(self, bucket: str, key: str) -> bytes:
        """Download an object from a COS bucket.

        GET /{bucket}/{key}

        Parameters
        ----------
        bucket:
            The source COS bucket name.
        key:
            The object key (path) within the bucket.

        Returns
        -------
        bytes
            The raw object content.
        """
        url = f"{self._base_url()}/{bucket}/{key}"
        # The client.request returns parsed JSON, but for binary objects
        # we need raw bytes. For now, use the HTTP client directly.
        token = await self.client._get_iam_token()
        resp = await self.client._http.get(
            url,
            headers={"Authorization": f"Bearer {token}"},
        )
        resp.raise_for_status()
        return resp.content
