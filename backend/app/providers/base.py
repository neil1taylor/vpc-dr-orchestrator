import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable

logger = logging.getLogger(__name__)


async def wait_for_status(
    poll_fn: Callable[[str], Awaitable[dict]],
    resource_id: str,
    target_status: str = "available",
    timeout: float = 300,
    interval: float = 5,
) -> dict:
    """Poll a resource until it reaches the target status or times out.

    Uses exponential backoff capped at 30s.
    """
    elapsed = 0.0
    current_interval = interval
    while elapsed < timeout:
        result = poll_fn(resource_id)
        if asyncio.iscoroutine(result) or asyncio.isfuture(result):
            result = await result
        status = result.get("status", "")
        if status == target_status:
            return result
        if status in ("failed", "deleting", "deleted"):
            raise RuntimeError(
                f"Resource {resource_id} reached terminal status '{status}'"
            )
        logger.debug(
            "Waiting for %s status=%s (want %s), elapsed=%.0fs",
            resource_id, status, target_status, elapsed,
        )
        await asyncio.sleep(current_interval)
        elapsed += current_interval
        current_interval = min(current_interval * 1.5, 30)
    raise TimeoutError(
        f"Resource {resource_id} did not reach '{target_status}' within {timeout}s"
    )


@runtime_checkable
class CloudProvider(Protocol):
    """Structural typing protocol for cloud provider implementations."""

    async def list_vpcs(self, region: str) -> list[dict]: ...

    async def list_instances(self, region: str, vpc_id: str | None = None) -> list[dict]: ...

    async def list_subnets(self, region: str, vpc_id: str | None = None) -> list[dict]: ...

    async def list_volumes(self, region: str) -> list[dict]: ...

    async def list_security_groups(self, region: str, vpc_id: str | None = None) -> list[dict]: ...

    async def list_network_acls(self, region: str) -> list[dict]: ...

    async def create_snapshot(self, volume_id: str) -> dict: ...

    async def list_snapshots(self, region: str) -> list[dict]: ...

    async def get_snapshot(self, snapshot_id: str) -> dict: ...

    async def delete_snapshot(self, snapshot_id: str) -> None: ...

    async def copy_snapshot_cross_region(
        self, snapshot_id: str, target_region: str
    ) -> dict: ...

    async def create_volume_from_snapshot(
        self, snapshot_id: str, name: str, zone: str
    ) -> dict: ...

    async def get_volume(self, volume_id: str) -> dict: ...

    async def create_instance(
        self,
        name: str,
        profile: str,
        vpc_id: str,
        zone: str,
        subnet_id: str,
        boot_volume_id: str,
        security_group_ids: list[str] | None = None,
    ) -> dict: ...

    async def get_instance(self, instance_id: str) -> dict: ...

    async def list_load_balancers(self, region: str) -> list[dict]: ...

    async def list_vpn_gateways(self, region: str) -> list[dict]: ...

    async def list_floating_ips(self, region: str) -> list[dict]: ...

    async def list_public_gateways(self, region: str) -> list[dict]: ...

    async def start_instance(self, instance_id: str) -> dict: ...

    async def stop_instance(self, instance_id: str) -> dict: ...
