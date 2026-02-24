"""Drift detector — captures topology snapshots and detects configuration drift."""

import json
import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.drift_check import DriftCheck
from app.models.resource import Resource
from app.models.topology_snapshot import TopologySnapshot
from app.services.notification import NotificationDispatcher

logger = logging.getLogger(__name__)

# Drift categories
CATEGORY_SUBNET_MISMATCH = "subnet_mismatch"
CATEGORY_SG_RULE_CHANGE = "sg_rule_change"
CATEGORY_INSTANCE_CHANGE = "instance_change"
CATEGORY_VPC_CHANGE = "vpc_change"
CATEGORY_ACL_CHANGE = "acl_change"
CATEGORY_LB_CHANGE = "lb_change"
CATEGORY_VPN_CHANGE = "vpn_change"
CATEGORY_FIP_CHANGE = "fip_change"

# Severity levels
SEVERITY_CRITICAL = "critical"
SEVERITY_WARNING = "warning"
SEVERITY_INFO = "info"

# Categories that are considered critical
CRITICAL_CATEGORIES = {
    CATEGORY_VPC_CHANGE,
    CATEGORY_SG_RULE_CHANGE,
    CATEGORY_LB_CHANGE,
    CATEGORY_VPN_CHANGE,
}


class DriftDetectorService:
    """Captures VPC topology snapshots and detects configuration drift
    between source and target environments."""

    async def capture_topology(
        self, app_id: UUID, db: AsyncSession
    ) -> dict:
        """Capture current source topology as JSON (VPCs, subnets, security
        groups, instances).

        Returns a dict with categorised resource lists.
        """
        result = await db.execute(
            select(Application).where(Application.id == app_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            raise ValueError(f"Application {app_id} not found")

        # Fetch all resources belonging to this application
        res_result = await db.execute(
            select(Resource)
            .where(Resource.application_id == app_id)
            .order_by(Resource.resource_type, Resource.name)
        )
        resources = res_result.scalars().all()

        topology: dict[str, list[dict]] = {
            "vpcs": [],
            "subnets": [],
            "security_groups": [],
            "instances": [],
            "acls": [],
            "volumes": [],
            "load_balancers": [],
            "vpn_gateways": [],
            "floating_ips": [],
        }

        for r in resources:
            raw = json.loads(r.raw_data) if r.raw_data and r.raw_data != "{}" else {}
            entry = {
                "resource_id": str(r.id),
                "crn": r.crn,
                "name": r.name,
                "resource_type": r.resource_type,
                "region": r.region,
                "vpc_id": r.vpc_id,
                "status": r.status,
                "raw": raw,
            }

            if r.resource_type == "vpc":
                topology["vpcs"].append(entry)
            elif r.resource_type == "subnet":
                topology["subnets"].append(entry)
            elif r.resource_type == "security_group":
                topology["security_groups"].append(entry)
            elif r.resource_type == "vsi":
                topology["instances"].append(entry)
            elif r.resource_type == "acl":
                topology["acls"].append(entry)
            elif r.resource_type == "volume":
                topology["volumes"].append(entry)
            elif r.resource_type == "load_balancer":
                topology["load_balancers"].append(entry)
            elif r.resource_type == "vpn_gateway":
                topology["vpn_gateways"].append(entry)
            elif r.resource_type == "floating_ip":
                topology["floating_ips"].append(entry)
            else:
                # Place unknown types in instances as a generic bucket
                topology["instances"].append(entry)

        topology["metadata"] = {
            "application_id": str(app_id),
            "application_name": app.name,
            "source_region": app.source_region,
            "target_region": app.target_region,
            "captured_at": datetime.now(UTC).isoformat(),
            "total_resources": len(resources),
        }

        return topology

    def compare_topologies(
        self, source_topology: dict, target_topology: dict
    ) -> list[dict]:
        """Compare source and target topologies, returning a list of drift items.

        Each drift item has:
        - category: one of the drift category constants
        - action: added, removed, modified
        - severity: critical, warning, info
        - resource_name: human-readable name
        - details: description of the drift
        """
        drifts: list[dict] = []

        # --- VPC drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("vpcs", []),
                target_topology.get("vpcs", []),
                CATEGORY_VPC_CHANGE,
            )
        )

        # --- Subnet drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("subnets", []),
                target_topology.get("subnets", []),
                CATEGORY_SUBNET_MISMATCH,
            )
        )

        # --- Security group drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("security_groups", []),
                target_topology.get("security_groups", []),
                CATEGORY_SG_RULE_CHANGE,
            )
        )

        # --- Instance drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("instances", []),
                target_topology.get("instances", []),
                CATEGORY_INSTANCE_CHANGE,
            )
        )

        # --- ACL drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("acls", []),
                target_topology.get("acls", []),
                CATEGORY_ACL_CHANGE,
            )
        )

        # --- Load balancer drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("load_balancers", []),
                target_topology.get("load_balancers", []),
                CATEGORY_LB_CHANGE,
            )
        )

        # --- VPN gateway drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("vpn_gateways", []),
                target_topology.get("vpn_gateways", []),
                CATEGORY_VPN_CHANGE,
            )
        )

        # --- Floating IP drift ---
        drifts.extend(
            self._compare_resource_lists(
                source_topology.get("floating_ips", []),
                target_topology.get("floating_ips", []),
                CATEGORY_FIP_CHANGE,
            )
        )

        return drifts

    def _compare_resource_lists(
        self,
        source_list: list[dict],
        target_list: list[dict],
        category: str,
    ) -> list[dict]:
        """Compare two lists of resources by name, detect added/removed/modified."""
        drifts: list[dict] = []
        severity = (
            SEVERITY_CRITICAL if category in CRITICAL_CATEGORIES else SEVERITY_WARNING
        )

        source_by_name = {r["name"]: r for r in source_list}
        target_by_name = {r["name"]: r for r in target_list}

        # Resources in source but not in target — missing in DR
        for name, src_res in source_by_name.items():
            if name not in target_by_name:
                drifts.append({
                    "category": category,
                    "action": "removed",
                    "severity": severity,
                    "resource_name": name,
                    "details": (
                        f"Resource '{name}' exists in source but is missing "
                        f"from target environment."
                    ),
                })

        # Resources in target but not in source — extra in DR
        for name, tgt_res in target_by_name.items():
            if name not in source_by_name:
                drifts.append({
                    "category": category,
                    "action": "added",
                    "severity": SEVERITY_INFO,
                    "resource_name": name,
                    "details": (
                        f"Resource '{name}' exists in target but not in source "
                        f"environment (unexpected addition)."
                    ),
                })

        # Resources in both — check for modifications
        for name in source_by_name:
            if name in target_by_name:
                src_res = source_by_name[name]
                tgt_res = target_by_name[name]
                modifications = self._detect_modifications(src_res, tgt_res)
                if modifications:
                    drifts.append({
                        "category": category,
                        "action": "modified",
                        "severity": severity,
                        "resource_name": name,
                        "details": (
                            f"Resource '{name}' has been modified: "
                            f"{'; '.join(modifications)}"
                        ),
                    })

        return drifts

    @staticmethod
    def _detect_modifications(source: dict, target: dict) -> list[str]:
        """Compare individual fields between source and target resource."""
        modifications: list[str] = []

        # Compare status
        if source.get("status") != target.get("status"):
            modifications.append(
                f"status changed from '{source.get('status')}' to "
                f"'{target.get('status')}'"
            )

        # Compare raw data keys of interest
        src_raw = source.get("raw", {})
        tgt_raw = target.get("raw", {})

        # Check security group rules
        if "rules" in src_raw or "rules" in tgt_raw:
            src_rules = src_raw.get("rules", [])
            tgt_rules = tgt_raw.get("rules", [])
            if len(src_rules) != len(tgt_rules):
                modifications.append(
                    f"rule count changed from {len(src_rules)} to {len(tgt_rules)}"
                )

        # Check subnet CIDR
        src_cidr = src_raw.get("ipv4_cidr_block")
        tgt_cidr = tgt_raw.get("ipv4_cidr_block")
        if src_cidr and tgt_cidr and src_cidr != tgt_cidr:
            modifications.append(
                f"CIDR changed from '{src_cidr}' to '{tgt_cidr}'"
            )

        # Check instance profile
        src_profile = src_raw.get("profile", {}).get("name")
        tgt_profile = tgt_raw.get("profile", {}).get("name")
        if src_profile and tgt_profile and src_profile != tgt_profile:
            modifications.append(
                f"profile changed from '{src_profile}' to '{tgt_profile}'"
            )

        # --- Load balancer comparisons ---
        # Pool count
        src_pools = src_raw.get("pools", [])
        tgt_pools = tgt_raw.get("pools", [])
        if src_pools or tgt_pools:
            if len(src_pools) != len(tgt_pools):
                modifications.append(
                    f"pool count changed from {len(src_pools)} to {len(tgt_pools)}"
                )

        # Listener ports
        src_listeners = src_raw.get("listeners", [])
        tgt_listeners = tgt_raw.get("listeners", [])
        src_listener_ports = sorted(li.get("port", 0) for li in src_listeners)
        tgt_listener_ports = sorted(li.get("port", 0) for li in tgt_listeners)
        if src_listeners or tgt_listeners:
            if src_listener_ports != tgt_listener_ports:
                modifications.append(
                    f"listener ports changed from {src_listener_ports} to "
                    f"{tgt_listener_ports}"
                )

        # Health monitor config
        for src_pool, tgt_pool in zip(src_pools, tgt_pools):
            src_hm = src_pool.get("health_monitor", {})
            tgt_hm = tgt_pool.get("health_monitor", {})
            if src_hm != tgt_hm:
                pool_name = src_pool.get("name", "unknown")
                modifications.append(
                    f"health monitor config changed on pool '{pool_name}'"
                )

        # LB is_public status
        if "is_public" in src_raw or "is_public" in tgt_raw:
            src_public = src_raw.get("is_public")
            tgt_public = tgt_raw.get("is_public")
            if src_public is not None and tgt_public is not None and src_public != tgt_public:
                modifications.append(
                    f"is_public changed from {src_public} to {tgt_public}"
                )

        # --- VPN gateway comparisons ---
        # Peer address
        src_connections = src_raw.get("connections", [])
        tgt_connections = tgt_raw.get("connections", [])
        for src_conn, tgt_conn in zip(src_connections, tgt_connections):
            src_peer = src_conn.get("peer_address")
            tgt_peer = tgt_conn.get("peer_address")
            if src_peer and tgt_peer and src_peer != tgt_peer:
                conn_name = src_conn.get("name", "unknown")
                modifications.append(
                    f"VPN peer address changed from '{src_peer}' to "
                    f"'{tgt_peer}' on connection '{conn_name}'"
                )

            # Local CIDRs
            src_local = sorted(src_conn.get("local_cidrs", []))
            tgt_local = sorted(tgt_conn.get("local_cidrs", []))
            if src_local != tgt_local:
                conn_name = src_conn.get("name", "unknown")
                modifications.append(
                    f"VPN local CIDRs changed on connection '{conn_name}'"
                )

            # Remote/peer CIDRs
            src_remote = sorted(src_conn.get("peer_cidrs", []))
            tgt_remote = sorted(tgt_conn.get("peer_cidrs", []))
            if src_remote != tgt_remote:
                conn_name = src_conn.get("name", "unknown")
                modifications.append(
                    f"VPN peer CIDRs changed on connection '{conn_name}'"
                )

        # VPN mode
        src_mode = src_raw.get("mode")
        tgt_mode = tgt_raw.get("mode")
        if src_mode and tgt_mode and src_mode != tgt_mode:
            modifications.append(
                f"VPN mode changed from '{src_mode}' to '{tgt_mode}'"
            )

        # Connection count mismatch
        if src_connections or tgt_connections:
            if len(src_connections) != len(tgt_connections):
                modifications.append(
                    f"VPN connection count changed from {len(src_connections)} "
                    f"to {len(tgt_connections)}"
                )

        # --- Floating IP comparisons ---
        # Target instance binding
        src_target = src_raw.get("target", {})
        tgt_target = tgt_raw.get("target", {})
        if src_target or tgt_target:
            src_target_id = src_target.get("id") if isinstance(src_target, dict) else None
            tgt_target_id = tgt_target.get("id") if isinstance(tgt_target, dict) else None
            if src_target_id != tgt_target_id:
                modifications.append(
                    f"floating IP target binding changed from '{src_target_id}' "
                    f"to '{tgt_target_id}'"
                )

        # Floating IP address
        src_address = src_raw.get("address")
        tgt_address = tgt_raw.get("address")
        if src_address and tgt_address and src_address != tgt_address:
            modifications.append(
                f"floating IP address changed from '{src_address}' to '{tgt_address}'"
            )

        return modifications

    async def check_drift(
        self, app_id: UUID, db: AsyncSession
    ) -> DriftCheck:
        """Capture current topology, compare with last stored target topology,
        and create a DriftCheck record.

        If no previous TopologySnapshot with a target_topology exists, the
        current capture is saved as a baseline and drift is reported as clean.
        """
        # Create drift check record in running state
        drift_check = DriftCheck(
            application_id=app_id,
            status="running",
            drifts_found=0,
            drifts_json="[]",
        )
        db.add(drift_check)
        await db.flush()

        try:
            # Capture current source topology
            current_topology = await self.capture_topology(app_id, db)

            # Find the most recent topology snapshot that has a target topology
            snap_result = await db.execute(
                select(TopologySnapshot)
                .where(
                    TopologySnapshot.application_id == app_id,
                    TopologySnapshot.target_topology.isnot(None),
                )
                .order_by(TopologySnapshot.created_at.desc())
                .limit(1)
            )
            last_snapshot = snap_result.scalar_one_or_none()

            if last_snapshot:
                target_topology = json.loads(last_snapshot.target_topology)
                drifts = self.compare_topologies(current_topology, target_topology)
            else:
                # No previous target topology — treat as baseline
                drifts = []

            # Save current topology as a new snapshot
            new_snapshot = TopologySnapshot(
                application_id=app_id,
                source_topology=json.dumps(current_topology),
                drift_status="drifted" if drifts else "clean",
                snapshot_type="drift_check",
            )
            db.add(new_snapshot)

            # Update drift check record
            drift_check.drifts_found = len(drifts)
            drift_check.drifts_json = json.dumps(drifts)
            drift_check.status = "completed"
            drift_check.checked_at = datetime.now(UTC)

            await db.commit()
            await db.refresh(drift_check)

            # Create alerts for critical drifts
            critical_drifts = [
                d for d in drifts if d["severity"] == SEVERITY_CRITICAL
            ]
            if critical_drifts:
                await self._create_drift_alerts(app_id, critical_drifts, db)

                # Dispatch multi-channel notification for critical drift
                try:
                    app_result = await db.execute(
                        select(Application).where(Application.id == app_id)
                    )
                    app = app_result.scalar_one_or_none()
                    if app:
                        drift_summary = "; ".join(
                            f"{d['category']}: {d['resource_name']}"
                            for d in critical_drifts[:5]
                        )
                        dispatcher = NotificationDispatcher()
                        await dispatcher.dispatch(
                            event_type="drift_critical",
                            severity="critical",
                            payload={
                                "title": f"Critical drift detected for {app.name}",
                                "message": (
                                    f"Drift check for application '{app.name}' found "
                                    f"{len(critical_drifts)} critical drift(s): {drift_summary}"
                                ),
                                "application_name": app.name,
                                "drift_count": len(critical_drifts),
                            },
                            account_id=app.account_id,
                            db=db,
                        )
                except Exception:
                    logger.warning(
                        "Failed to dispatch drift_critical notification for app %s",
                        app_id,
                    )

            logger.info(
                "Drift check completed for application %s: %d drifts found (%d critical)",
                app_id,
                len(drifts),
                len(critical_drifts),
            )

        except Exception as exc:
            drift_check.status = "failed"
            drift_check.drifts_json = json.dumps([{"error": str(exc)}])
            await db.commit()
            await db.refresh(drift_check)
            logger.exception("Drift check failed for application %s", app_id)

        return drift_check

    async def get_drift_history(
        self,
        app_id: UUID,
        db: AsyncSession,
        limit: int = 20,
    ) -> list[DriftCheck]:
        """Return recent drift checks for the given application."""
        result = await db.execute(
            select(DriftCheck)
            .where(DriftCheck.application_id == app_id)
            .order_by(DriftCheck.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_topology_snapshots(
        self,
        app_id: UUID,
        db: AsyncSession,
        limit: int = 10,
    ) -> list[TopologySnapshot]:
        """Return recent topology snapshots for the given application."""
        result = await db.execute(
            select(TopologySnapshot)
            .where(TopologySnapshot.application_id == app_id)
            .order_by(TopologySnapshot.created_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def save_topology_snapshot(
        self,
        app_id: UUID,
        source_topology: dict,
        target_topology: dict | None,
        terraform_hcl: str | None,
        db: AsyncSession,
    ) -> TopologySnapshot:
        """Persist a topology snapshot with optional target and HCL."""
        snapshot = TopologySnapshot(
            application_id=app_id,
            source_topology=json.dumps(source_topology),
            target_topology=json.dumps(target_topology) if target_topology else None,
            terraform_hcl=terraform_hcl,
            drift_status="unknown",
            snapshot_type="manual",
        )
        db.add(snapshot)
        await db.commit()
        await db.refresh(snapshot)
        return snapshot

    async def _create_drift_alerts(
        self,
        app_id: UUID,
        critical_drifts: list[dict],
        db: AsyncSession,
    ) -> None:
        """Create alerts via the alerting service for critical drifts."""
        try:
            from app.services.alerting import AlertingService

            alerting = AlertingService()
            drift_summary = "; ".join(
                f"{d['category']}: {d['resource_name']}" for d in critical_drifts[:5]
            )
            await alerting.create_alert(
                db=db,
                severity="critical",
                title=f"Critical drift detected ({len(critical_drifts)} items)",
                message=(
                    f"Drift check for application {app_id} found "
                    f"{len(critical_drifts)} critical drift(s): {drift_summary}"
                ),
                app_id=app_id,
            )
        except Exception:
            logger.exception(
                "Failed to create drift alert for application %s", app_id
            )


drift_detector = DriftDetectorService()
