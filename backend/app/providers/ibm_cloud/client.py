"""IBM Cloud API client with IAM authentication, retry logic, and rate limit handling."""

import asyncio
import logging
import time

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class IBMCloudClient:
    """SDK client factory with IAM authentication and retry logic."""

    def __init__(self):
        self.api_key = settings.ibm_cloud_api_key
        self.region = settings.ibm_cloud_region
        self._token: str | None = None
        self._token_expires_at: float = 0
        self._http = httpx.AsyncClient(timeout=30.0)

    async def _get_iam_token(self) -> str:
        """Get IAM token, refreshing if expired or about to expire."""
        now = time.time()
        if self._token and now < self._token_expires_at - 60:
            return self._token

        resp = await self._http.post(
            "https://iam.cloud.ibm.com/identity/token",
            data={
                "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
                "apikey": self.api_key,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        resp.raise_for_status()
        data = resp.json()
        self._token = data["access_token"]
        self._token_expires_at = now + data.get("expires_in", 3600)
        return self._token

    async def request(
        self,
        method: str,
        url: str,
        max_retries: int = 3,
        **kwargs,
    ) -> dict:
        """Make an authenticated HTTP request with exponential backoff retry.

        Retries on:
        - 429 Too Many Requests (rate limited)
        - 500, 502, 503, 504 (server errors)
        - Network/timeout errors
        """
        last_exc: Exception | None = None

        for attempt in range(max_retries + 1):
            try:
                token = await self._get_iam_token()
                headers = kwargs.pop("headers", {})
                headers["Authorization"] = f"Bearer {token}"

                resp = await self._http.request(method, url, headers=headers, **kwargs)

                # Rate limited — wait and retry
                if resp.status_code == 429:
                    retry_after = int(resp.headers.get("Retry-After", 2))
                    wait = min(retry_after, 30)
                    logger.warning(
                        "Rate limited (429) on %s %s, waiting %ds (attempt %d/%d)",
                        method,
                        url,
                        wait,
                        attempt + 1,
                        max_retries + 1,
                    )
                    await asyncio.sleep(wait)
                    continue

                # Server errors — retry with backoff
                if resp.status_code in (500, 502, 503, 504):
                    wait = min(2**attempt, 30)
                    logger.warning(
                        "Server error %d on %s %s, retrying in %ds (attempt %d/%d)",
                        resp.status_code,
                        method,
                        url,
                        wait,
                        attempt + 1,
                        max_retries + 1,
                    )
                    await asyncio.sleep(wait)
                    continue

                # Token expired — refresh and retry
                if resp.status_code == 401:
                    self._token = None
                    self._token_expires_at = 0
                    if attempt < max_retries:
                        continue

                resp.raise_for_status()
                return resp.json()

            except httpx.TimeoutException as exc:
                last_exc = exc
                wait = min(2**attempt, 30)
                logger.warning(
                    "Timeout on %s %s, retrying in %ds (attempt %d/%d)",
                    method,
                    url,
                    wait,
                    attempt + 1,
                    max_retries + 1,
                )
                await asyncio.sleep(wait)

            except httpx.ConnectError as exc:
                last_exc = exc
                wait = min(2**attempt, 30)
                logger.warning(
                    "Connection error on %s %s, retrying in %ds (attempt %d/%d)",
                    method,
                    url,
                    wait,
                    attempt + 1,
                    max_retries + 1,
                )
                await asyncio.sleep(wait)

        raise last_exc or httpx.HTTPError(f"Request failed after {max_retries + 1} attempts")

    async def close(self):
        await self._http.aclose()
