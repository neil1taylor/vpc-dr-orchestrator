"""IBM Cloud DNS Services provider.

Provides access to the IBM Cloud DNS Services API for managing DNS zones
and records, used during failover to redirect traffic to the target region.
"""

import logging

from app.config import settings
from app.providers.ibm_cloud.client import IBMCloudClient

logger = logging.getLogger(__name__)

DNS_API_BASE = "https://api.dns-svcs.cloud.ibm.com/v1"


class DNSProvider:
    """IBM Cloud DNS Services operations."""

    def __init__(self, client: IBMCloudClient):
        self.client = client
        self._instance_id = settings.dns_service_instance_id

    @property
    def instance_id(self) -> str:
        if not self._instance_id:
            raise ValueError(
                "DNS service instance ID not configured. "
                "Set DNS_SERVICE_INSTANCE_ID environment variable."
            )
        return self._instance_id

    async def list_zones(self) -> list[dict]:
        """List all DNS zones accessible by the configured account.

        GET /v1/instances/{instance_id}/dnszones

        Returns
        -------
        list[dict]
            List of DNS zone objects with ``id``, ``name``, ``state``, etc.
        """
        url = f"{DNS_API_BASE}/instances/{self.instance_id}/dnszones"
        data = await self.client.request("GET", url)
        return data.get("dnszones", [])

    async def update_record(self, zone_id: str, record_id: str, data: dict) -> dict:
        """Update a DNS resource record (e.g. A, CNAME) for failover.

        PUT /v1/instances/{instance_id}/dnszones/{zone_id}/resource_records/{record_id}

        Parameters
        ----------
        zone_id:
            The DNS zone containing the record.
        record_id:
            The resource record to update.
        data:
            Record data to set (e.g. ``{"rdata": {"ip": "10.0.0.1"}, "ttl": 60}``).

        Returns
        -------
        dict
            The updated resource record object.
        """
        url = (
            f"{DNS_API_BASE}/instances/{self.instance_id}"
            f"/dnszones/{zone_id}/resource_records/{record_id}"
        )
        result = await self.client.request("PUT", url, json=data)
        return result
