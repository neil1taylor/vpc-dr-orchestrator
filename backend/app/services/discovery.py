"""Discovery service — orchestrates VPC resource scanning."""

import asyncio
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.auto_assignment import AutoAssignmentRule
from app.models.resource import Resource
from app.providers.factory import get_vpc_provider
from app.schemas.discovery import ScanStatus
from app.schemas.resource import ResourceResponse


@dataclass
class ScanState:
    scan_id: str
    account_id: uuid.UUID
    status: ScanStatus = ScanStatus.pending
    resources_found: int = 0
    resources: list[ResourceResponse] = field(default_factory=list)
    error: str | None = None
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class DiscoveryService:
    """Scans VPC resources via cloud provider and persists to DB."""

    def __init__(self) -> None:
        self._scans: dict[str, ScanState] = {}

    async def start_scan(
        self,
        account_id: uuid.UUID,
        region: str,
        vpc_id: str | None,
        db: AsyncSession,
    ) -> ScanState:
        scan_id = str(uuid.uuid4())
        state = ScanState(scan_id=scan_id, account_id=account_id, status=ScanStatus.running)
        self._scans[scan_id] = state

        asyncio.create_task(self._run_scan(scan_id, account_id, region, vpc_id, db))
        return state

    async def get_scan(self, scan_id: str) -> ScanState | None:
        return self._scans.get(scan_id)

    async def _run_scan(
        self,
        scan_id: str,
        account_id: uuid.UUID,
        region: str,
        vpc_id: str | None,
        db: AsyncSession,
    ) -> None:
        state = self._scans[scan_id]
        try:
            provider = get_vpc_provider()

            # Run discovery calls in parallel
            vpcs_task = asyncio.create_task(provider.list_vpcs(region))
            instances_task = asyncio.create_task(provider.list_instances(region, vpc_id))
            subnets_task = asyncio.create_task(provider.list_subnets(region, vpc_id))
            volumes_task = asyncio.create_task(provider.list_volumes(region))
            sgs_task = asyncio.create_task(provider.list_security_groups(region, vpc_id))
            acls_task = asyncio.create_task(provider.list_network_acls(region))
            lbs_task = asyncio.create_task(provider.list_load_balancers(region))
            vpns_task = asyncio.create_task(provider.list_vpn_gateways(region))
            fips_task = asyncio.create_task(provider.list_floating_ips(region))
            pgws_task = asyncio.create_task(provider.list_public_gateways(region))

            (
                vpcs,
                instances,
                subnets,
                volumes,
                sgs,
                acls,
                load_balancers,
                vpn_gateways,
                floating_ips,
                public_gateways,
            ) = await asyncio.gather(
                vpcs_task,
                instances_task,
                subnets_task,
                volumes_task,
                sgs_task,
                acls_task,
                lbs_task,
                vpns_task,
                fips_task,
                pgws_task,
            )

            # Normalize into Resource records
            resources_data = []

            for vpc in vpcs:
                resources_data.append(self._normalize("vpc", vpc, region, vpc["id"], account_id))

            for inst in instances:
                inst_vpc_id = inst.get("vpc", {}).get("id", "")
                resources_data.append(self._normalize("vsi", inst, region, inst_vpc_id, account_id))

            for sub in subnets:
                sub_vpc_id = sub.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("subnet", sub, region, sub_vpc_id, account_id)
                )

            for vol in volumes:
                # Derive vpc_id from attached instance if available
                attachments = vol.get("volume_attachments", [])
                vol_vpc_id = ""
                if attachments:
                    inst_id = attachments[0].get("instance", {}).get("id", "")
                    # Find matching instance to get vpc_id
                    for inst in instances:
                        if inst["id"] == inst_id:
                            vol_vpc_id = inst.get("vpc", {}).get("id", "")
                            break
                resources_data.append(
                    self._normalize("volume", vol, region, vol_vpc_id, account_id)
                )

            for sg in sgs:
                sg_vpc_id = sg.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("security_group", sg, region, sg_vpc_id, account_id)
                )

            for acl in acls:
                acl_vpc_id = acl.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("network_acl", acl, region, acl_vpc_id, account_id)
                )

            for lb in load_balancers:
                lb_vpc_id = lb.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("load_balancer", lb, region, lb_vpc_id, account_id)
                )

            for vpn in vpn_gateways:
                vpn_vpc_id = vpn.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("vpn_gateway", vpn, region, vpn_vpc_id, account_id)
                )

            for fip in floating_ips:
                # Floating IPs are not directly tied to a VPC; derive from
                # the target instance if possible, otherwise leave empty.
                fip_vpc_id = fip.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("floating_ip", fip, region, fip_vpc_id, account_id)
                )

            for pgw in public_gateways:
                pgw_vpc_id = pgw.get("vpc", {}).get("id", "")
                resources_data.append(
                    self._normalize("public_gateway", pgw, region, pgw_vpc_id, account_id)
                )

            # Upsert into DB — use a fresh session since the original may be closed
            async with async_session_factory() as session:
                for rd in resources_data:
                    result = await session.execute(
                        select(Resource).where(Resource.crn == rd["crn"])
                    )
                    existing = result.scalar_one_or_none()
                    if existing:
                        for k, v in rd.items():
                            if k != "id":
                                setattr(existing, k, v)
                    else:
                        session.add(Resource(**rd))

                await session.commit()

                # Read back for response
                result = await session.execute(
                    select(Resource).where(
                        Resource.account_id == account_id,
                        Resource.region == region,
                    )
                )
                db_resources = result.scalars().all()

            state.resources = [ResourceResponse.model_validate(r) for r in db_resources]
            state.resources_found = len(state.resources)
            state.status = ScanStatus.completed

        except Exception as exc:
            state.status = ScanStatus.failed
            state.error = str(exc)

    @staticmethod
    def _normalize(
        resource_type: str,
        raw: dict,
        region: str,
        vpc_id: str,
        account_id: uuid.UUID,
    ) -> dict:
        return {
            "crn": raw.get("crn", f"crn:mock:{raw['id']}"),
            "name": raw.get("name", "unknown"),
            "resource_type": resource_type,
            "region": region,
            "vpc_id": vpc_id,
            "status": raw.get("status", "unknown"),
            "raw_data": json.dumps(raw),
            "account_id": account_id,
        }

    @staticmethod
    async def auto_assign_resources(
        resources: list[Resource],
        rules: list[AutoAssignmentRule],
        db: AsyncSession,
    ) -> list[dict]:
        """Match discovered resources against auto-assignment rules.

        Evaluates each resource against all enabled rules (sorted by priority
        descending so higher-priority rules win). Supports four rule types:

        - **tag**: Matches if the resource's raw_data tags contain a tag whose
          ``key`` equals ``rule.match_key`` and ``value`` equals ``rule.match_value``.
        - **name_pattern**: Matches if the resource name matches the
          ``rule.match_value`` regex pattern. ``match_key`` is ignored.
        - **vpc**: Matches if the resource's ``vpc_id`` equals ``rule.match_value``.
          ``match_key`` is ignored.
        - **subnet**: Matches if the resource's raw_data contains a subnet
          whose ``id`` equals ``rule.match_value``. ``match_key`` is ignored.

        Parameters
        ----------
        resources:
            List of discovered Resource ORM objects.
        rules:
            List of AutoAssignmentRule ORM objects.
        db:
            Async database session (used for committing assignments).

        Returns
        -------
        list[dict]
            Assignment suggestions, each with ``resource_id``, ``resource_name``,
            ``rule_id``, ``rule_name``, ``target_application_id``, and ``match_reason``.
        """
        # Sort rules by priority descending (highest priority first)
        sorted_rules = sorted(
            [r for r in rules if r.enabled],
            key=lambda r: r.priority,
            reverse=True,
        )

        suggestions: list[dict] = []
        assigned_resource_ids: set[uuid.UUID] = set()

        for rule in sorted_rules:
            for resource in resources:
                # Skip already-assigned resources (higher-priority rule won)
                if resource.id in assigned_resource_ids:
                    continue

                matched = False
                match_reason = ""

                if rule.rule_type == "tag":
                    # Parse raw_data to check tags
                    try:
                        raw = (
                            json.loads(resource.raw_data)
                            if isinstance(resource.raw_data, str)
                            else resource.raw_data
                        )
                    except (json.JSONDecodeError, TypeError):
                        raw = {}
                    tags = raw.get("tags", [])
                    # Tags can be list of strings ("key:value") or list of dicts
                    for tag in tags:
                        if isinstance(tag, dict):
                            if (
                                tag.get("key") == rule.match_key
                                and tag.get("value") == rule.match_value
                            ):
                                matched = True
                                match_reason = f"tag {rule.match_key}={rule.match_value}"
                                break
                        elif isinstance(tag, str) and ":" in tag:
                            t_key, t_val = tag.split(":", 1)
                            if (
                                t_key.strip() == rule.match_key
                                and t_val.strip() == rule.match_value
                            ):
                                matched = True
                                match_reason = f"tag {rule.match_key}={rule.match_value}"
                                break

                elif rule.rule_type == "name_pattern":
                    try:
                        if re.search(rule.match_value, resource.name, re.IGNORECASE):
                            matched = True
                            match_reason = f"name matches pattern '{rule.match_value}'"
                    except re.error:
                        # Invalid regex — skip silently
                        pass

                elif rule.rule_type == "vpc":
                    if resource.vpc_id == rule.match_value:
                        matched = True
                        match_reason = f"vpc_id={rule.match_value}"

                elif rule.rule_type == "subnet":
                    # Check if resource is in the target subnet
                    try:
                        raw = (
                            json.loads(resource.raw_data)
                            if isinstance(resource.raw_data, str)
                            else resource.raw_data
                        )
                    except (json.JSONDecodeError, TypeError):
                        raw = {}
                    # VSIs have primary_network_interface.subnet.id
                    subnet_id = (
                        raw.get("primary_network_interface", {}).get("subnet", {}).get("id", "")
                    )
                    # Subnets have their own id
                    if not subnet_id and resource.resource_type == "subnet":
                        subnet_id = raw.get("id", "")
                    if subnet_id == rule.match_value:
                        matched = True
                        match_reason = f"subnet_id={rule.match_value}"

                if matched:
                    assigned_resource_ids.add(resource.id)
                    suggestions.append(
                        {
                            "resource_id": str(resource.id),
                            "resource_name": resource.name,
                            "rule_id": str(rule.id),
                            "rule_name": rule.name,
                            "target_application_id": str(rule.target_application_id),
                            "match_reason": match_reason,
                        }
                    )

        return suggestions

    @staticmethod
    def detect_workloads(resources: list[dict]) -> list[dict]:
        """Analyze resources to detect database and other workload types.

        Examines instance names, profiles, and volume sizes for indicators
        of database, cache, web, and application workloads.
        """
        import re

        db_name_patterns = re.compile(
            r"(postgres|mysql|mariadb|mongo|redis|elastic"
            r"|cassandra|db-|database|etcd|cockroach)",
            re.IGNORECASE,
        )
        db_profiles = {"mx2-2x16", "mx2-4x32", "mx2-8x64", "mx2-16x128"}
        large_volume_threshold = 500  # GB

        workloads = []
        for r in resources:
            name = r.get("name", "")
            raw_data = r.get("raw_data", "{}")
            if isinstance(raw_data, str):
                try:
                    raw = json.loads(raw_data)
                except (json.JSONDecodeError, TypeError):
                    raw = {}
            else:
                raw = raw_data

            indicators = []
            workload_type = "general"
            confidence = 0

            # Check name patterns
            if db_name_patterns.search(name):
                indicators.append("name_pattern")
                workload_type = "database"
                confidence += 40

            # Check profile (memory-optimized = database indicator)
            profile = raw.get("profile", {}).get("name", "")
            if profile in db_profiles:
                indicators.append("memory_optimized_profile")
                if workload_type != "database":
                    workload_type = "database"
                confidence += 30

            # Check volume sizes
            capacity = raw.get("capacity", 0)
            if capacity >= large_volume_threshold:
                indicators.append("large_volume")
                confidence += 20

            # Check for attached data volumes
            attachments = raw.get("volume_attachments", [])
            if len(attachments) > 1:
                indicators.append("multiple_volumes")
                confidence += 10

            if indicators:
                workloads.append(
                    {
                        "resource_id": r.get("id") or r.get("crn"),
                        "resource_name": name,
                        "workload_type": workload_type,
                        "confidence": min(confidence, 100),
                        "indicators": indicators,
                    }
                )

        return workloads


# Module-level singleton
discovery_service = DiscoveryService()
