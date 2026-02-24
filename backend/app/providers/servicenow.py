"""ServiceNow REST API provider — incidents and change requests."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

# Timeout for outbound HTTP calls (seconds)
HTTP_TIMEOUT = 15.0


class ServiceNowProvider:
    """Thin wrapper around the ServiceNow Table API.

    Supports Basic Auth (username/password) or Bearer token (OAuth).
    """

    def __init__(
        self,
        instance_url: str,
        username: str | None = None,
        password: str | None = None,
        oauth_token: str | None = None,
    ) -> None:
        # Normalise instance URL (strip trailing slash)
        self.instance_url = instance_url.rstrip("/")
        self._username = username
        self._password = password
        self._oauth_token = oauth_token

    # ---- Internal helpers ----

    def _headers(self) -> dict[str, str]:
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        if self._oauth_token:
            headers["Authorization"] = f"Bearer {self._oauth_token}"
        return headers

    def _auth(self) -> httpx.BasicAuth | None:
        if self._username and self._password:
            return httpx.BasicAuth(self._username, self._password)
        return None

    def _table_url(self, table: str) -> str:
        return f"{self.instance_url}/api/now/table/{table}"

    async def _request(
        self,
        method: str,
        url: str,
        json_body: dict | None = None,
    ) -> dict[str, Any]:
        """Execute an HTTP request against the ServiceNow REST API."""
        async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as client:
            resp = await client.request(
                method,
                url,
                json=json_body,
                headers=self._headers(),
                auth=self._auth(),
            )
            resp.raise_for_status()
            return resp.json()

    # ---- Incident operations ----

    async def create_incident(
        self,
        short_description: str,
        description: str,
        urgency: int = 2,
        impact: int = 2,
        category: str = "Software",
    ) -> dict[str, Any]:
        """Create a new incident in ServiceNow.

        Args:
            short_description: Brief one-line summary.
            description: Full description of the incident.
            urgency: 1 (High), 2 (Medium), 3 (Low).
            impact: 1 (High), 2 (Medium), 3 (Low).
            category: ServiceNow incident category.

        Returns:
            ServiceNow response containing the ``result`` object with ``sys_id``.
        """
        body = {
            "short_description": short_description,
            "description": description,
            "urgency": str(urgency),
            "impact": str(impact),
            "category": category,
        }
        url = self._table_url("incident")
        logger.info("Creating ServiceNow incident: %s", short_description)
        return await self._request("POST", url, json_body=body)

    async def update_incident(
        self,
        sys_id: str,
        updates: dict[str, Any],
    ) -> dict[str, Any]:
        """Update an existing incident.

        Args:
            sys_id: The ServiceNow ``sys_id`` of the incident.
            updates: Dictionary of field names to new values.

        Returns:
            ServiceNow response containing the updated ``result`` object.
        """
        url = f"{self._table_url('incident')}/{sys_id}"
        logger.info("Updating ServiceNow incident %s", sys_id)
        return await self._request("PATCH", url, json_body=updates)

    async def get_incident(self, sys_id: str) -> dict[str, Any]:
        """Retrieve a single incident by ``sys_id``.

        Returns:
            ServiceNow response containing the ``result`` object.
        """
        url = f"{self._table_url('incident')}/{sys_id}"
        logger.info("Fetching ServiceNow incident %s", sys_id)
        return await self._request("GET", url)

    # ---- Change Request operations ----

    async def create_change_request(
        self,
        short_description: str,
        description: str,
        type: str = "normal",
        risk: str = "moderate",
        impact: int = 2,
    ) -> dict[str, Any]:
        """Create a change request in ServiceNow.

        Args:
            short_description: Brief one-line summary.
            description: Full description of the change.
            type: Change type — ``normal``, ``standard``, ``emergency``.
            risk: Risk assessment — ``high``, ``moderate``, ``low``.
            impact: 1 (High), 2 (Medium), 3 (Low).

        Returns:
            ServiceNow response containing the ``result`` object with ``sys_id``.
        """
        body = {
            "short_description": short_description,
            "description": description,
            "type": type,
            "risk": risk,
            "impact": str(impact),
        }
        url = self._table_url("change_request")
        logger.info("Creating ServiceNow change request: %s", short_description)
        return await self._request("POST", url, json_body=body)

    # ---- Utility ----

    async def test_connection(self) -> bool:
        """Verify connectivity by querying the incident table with a limit of 1.

        Returns:
            ``True`` if the API responds successfully, ``False`` otherwise.
        """
        url = f"{self._table_url('incident')}?sysparm_limit=1"
        try:
            await self._request("GET", url)
            logger.info("ServiceNow connection test succeeded")
            return True
        except Exception:
            logger.exception("ServiceNow connection test failed")
            return False
