"""Topology cloner — generates Terraform HCL to replicate VPC networking."""

import json
import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.resource import Resource

logger = logging.getLogger(__name__)

# Zone remapping: source zone suffix → target zone suffix
ZONE_REMAP = {
    "us-south-1": "us-east-1",
    "us-south-2": "us-east-2",
    "us-south-3": "us-east-3",
    "us-east-1": "us-south-1",
    "us-east-2": "us-south-2",
    "us-east-3": "us-south-3",
    "eu-gb-1": "eu-de-1",
    "eu-gb-2": "eu-de-2",
    "eu-gb-3": "eu-de-3",
    "eu-de-1": "eu-gb-1",
    "eu-de-2": "eu-gb-2",
    "eu-de-3": "eu-gb-3",
    "jp-tok-1": "au-syd-1",
    "jp-tok-2": "au-syd-2",
    "jp-tok-3": "au-syd-3",
    "au-syd-1": "jp-tok-1",
    "au-syd-2": "jp-tok-2",
    "au-syd-3": "jp-tok-3",
}


def _remap_zone(source_zone: str, target_region: str) -> str:
    """Remap a source zone to the equivalent zone in the target region."""
    mapped = ZONE_REMAP.get(source_zone)
    if mapped:
        return mapped
    # Fallback: replace region prefix
    suffix = source_zone.rsplit("-", 1)[-1] if "-" in source_zone else "1"
    return f"{target_region}-{suffix}"


class TopologyCloner:
    """Replicates VPC networking via Terraform HCL generation."""

    async def clone_topology(
        self,
        application_id: UUID,
        target_region: str,
        db: AsyncSession,
    ) -> dict:
        """Generate Terraform HCL to clone VPC topology to target region.

        Handles: VPCs, subnets, security groups, and network ACLs.
        """
        result = await db.execute(
            select(Application).where(Application.id == application_id)
        )
        app = result.scalar_one_or_none()
        if not app:
            return {"error": "Application not found"}

        # Get all resources for this application
        res_result = await db.execute(
            select(Resource).where(Resource.application_id == application_id)
        )
        resources = res_result.scalars().all()

        if not resources:
            return {
                "status": "no_resources",
                "message": "No resources assigned to this application",
                "terraform_hcl": "",
            }

        # Parse raw data for each resource
        parsed = []
        for r in resources:
            raw = json.loads(r.raw_data) if r.raw_data and r.raw_data != "{}" else {}
            parsed.append({
                "resource": r,
                "raw": raw,
                "type": r.resource_type,
            })

        # Collect unique VPCs referenced by the application's resources
        vpc_ids = set()
        for p in parsed:
            vpc_id = p["resource"].vpc_id
            if vpc_id:
                vpc_ids.add(vpc_id)

        # Generate Terraform
        hcl_blocks = []
        hcl_blocks.append(self._generate_provider_block(target_region))
        hcl_blocks.append("")

        # VPC blocks
        vpc_map = {}  # old vpc_id → terraform resource name
        for i, vpc_id in enumerate(sorted(vpc_ids)):
            tf_name = f"dr_vpc_{i}"
            vpc_map[vpc_id] = tf_name
            vpc_resource = next(
                (p for p in parsed if p["type"] == "vpc" and p["raw"].get("id") == vpc_id),
                None,
            )
            vpc_name = (
                vpc_resource["raw"].get("name", f"dr-vpc-{i}")
                if vpc_resource
                else f"dr-vpc-{i}"
            )
            hcl_blocks.append(self._generate_vpc_block(tf_name, vpc_name, target_region))

        # Subnet blocks
        subnet_resources = [p for p in parsed if p["type"] == "subnet"]
        for i, p in enumerate(subnet_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            source_zone = raw.get("zone", {}).get("name", "")
            target_zone = _remap_zone(source_zone, target_region)
            cidr = raw.get("ipv4_cidr_block", f"10.240.{i * 64}.0/24")
            name = raw.get("name", f"dr-subnet-{i}")
            hcl_blocks.append(
                self._generate_subnet_block(f"dr_subnet_{i}", name, tf_vpc, target_zone, cidr)
            )

        # Security group blocks
        sg_resources = [p for p in parsed if p["type"] == "security_group"]
        for i, p in enumerate(sg_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            name = raw.get("name", f"dr-sg-{i}")
            rules = raw.get("rules", [])
            hcl_blocks.append(
                self._generate_security_group_block(f"dr_sg_{i}", name, tf_vpc, rules)
            )

        # Network ACL blocks
        acl_resources = [p for p in parsed if p["type"] == "network_acl"]
        for i, p in enumerate(acl_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            name = raw.get("name", f"dr-acl-{i}")
            rules = raw.get("rules", [])
            hcl_blocks.append(
                self._generate_network_acl_block(f"dr_acl_{i}", name, tf_vpc, rules)
            )

        # Build a map of source subnet IDs → Terraform resource names
        subnet_tf_map: dict[str, str] = {}
        for i, p in enumerate(subnet_resources):
            raw_id = p["raw"].get("id", "")
            if raw_id:
                subnet_tf_map[raw_id] = f"dr_subnet_{i}"

        # Public gateway blocks
        pgw_resources = [p for p in parsed if p["type"] == "public_gateway"]
        for i, p in enumerate(pgw_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            source_zone = raw.get("zone", {}).get("name", "")
            target_zone = _remap_zone(source_zone, target_region)
            hcl_blocks.append(
                self._generate_public_gateway_block(
                    f"dr_pgw_{i}", raw, tf_vpc, target_zone
                )
            )

        # Load balancer blocks
        lb_resources = [p for p in parsed if p["type"] == "load_balancer"]
        for i, p in enumerate(lb_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            # Resolve subnet Terraform names from source subnet IDs
            lb_subnet_ids = [s.get("id", "") for s in raw.get("subnets", [])]
            lb_subnet_tfs = [
                subnet_tf_map[sid] for sid in lb_subnet_ids if sid in subnet_tf_map
            ]
            hcl_blocks.append(
                self._generate_load_balancer_block(
                    f"dr_lb_{i}", raw, tf_vpc, lb_subnet_tfs
                )
            )

        # VPN gateway blocks
        vpn_resources = [p for p in parsed if p["type"] == "vpn_gateway"]
        for i, p in enumerate(vpn_resources):
            raw = p["raw"]
            vpc_id = p["resource"].vpc_id
            tf_vpc = vpc_map.get(vpc_id, "dr_vpc_0")
            # Resolve the VPN gateway's subnet to a Terraform name
            vpn_subnet_id = raw.get("subnet", {}).get("id", "")
            vpn_subnet_tf = subnet_tf_map.get(vpn_subnet_id, "dr_subnet_0")
            hcl_blocks.append(
                self._generate_vpn_gateway_block(
                    f"dr_vpn_{i}", raw, tf_vpc, vpn_subnet_tf
                )
            )

        # Floating IP blocks
        fip_resources = [p for p in parsed if p["type"] == "floating_ip"]
        for i, p in enumerate(fip_resources):
            raw = p["raw"]
            # Remap zone to target region
            source_zone = raw.get("zone", {}).get("name", "")
            if source_zone:
                target_zone = _remap_zone(source_zone, target_region)
                raw = {**raw, "zone": {"name": target_zone}}
            # Floating IPs reference target instances — use placeholder for now
            target_ref = raw.get("target", {}).get("id")
            target_instance_tf = None
            if target_ref:
                # Leave as None; the DR instance doesn't exist yet
                target_instance_tf = None
            hcl_blocks.append(
                self._generate_floating_ip_block(
                    f"dr_fip_{i}", raw, target_instance_tf
                )
            )

        terraform_hcl = "\n".join(hcl_blocks)

        # Save a topology snapshot for drift detection baseline
        try:
            from app.services.drift_detector import drift_detector

            resources_cloned = {
                "vpcs": len(vpc_ids),
                "subnets": len(subnet_resources),
                "security_groups": len(sg_resources),
                "network_acls": len(acl_resources),
                "load_balancers": len(lb_resources),
                "vpn_gateways": len(vpn_resources),
                "floating_ips": len(fip_resources),
                "public_gateways": len(pgw_resources),
            }
            await drift_detector.save_topology_snapshot(
                app_id=application_id,
                source_topology=resources_cloned,
                target_topology=None,
                terraform_hcl=terraform_hcl,
                db=db,
            )
            logger.info(
                "Saved topology snapshot for application %s after cloning",
                application_id,
            )
        except Exception:
            logger.exception(
                "Failed to save topology snapshot for application %s",
                application_id,
            )

        return {
            "status": "generated",
            "application_id": str(application_id),
            "source_region": app.source_region,
            "target_region": target_region,
            "resources_cloned": {
                "vpcs": len(vpc_ids),
                "subnets": len(subnet_resources),
                "security_groups": len(sg_resources),
                "network_acls": len(acl_resources),
                "load_balancers": len(lb_resources),
                "vpn_gateways": len(vpn_resources),
                "floating_ips": len(fip_resources),
                "public_gateways": len(pgw_resources),
            },
            "terraform_hcl": terraform_hcl,
        }

    @staticmethod
    def _generate_provider_block(region: str) -> str:
        return f'''terraform {{
  required_providers {{
    ibm = {{
      source  = "IBM-Cloud/ibm"
      version = "~> 1.60"
    }}
  }}
}}

provider "ibm" {{
  region = "{region}"
}}'''

    @staticmethod
    def _generate_vpc_block(tf_name: str, name: str, region: str) -> str:
        return f'''
resource "ibm_is_vpc" "{tf_name}" {{
  name           = "{name}-dr"
  resource_group = var.resource_group_id
  tags           = ["dr-orchestrator", "dr-clone"]
}}'''

    @staticmethod
    def _generate_subnet_block(
        tf_name: str, name: str, vpc_tf: str, zone: str, cidr: str
    ) -> str:
        return f'''
resource "ibm_is_subnet" "{tf_name}" {{
  name            = "{name}-dr"
  vpc             = ibm_is_vpc.{vpc_tf}.id
  zone            = "{zone}"
  ipv4_cidr_block = "{cidr}"
  tags            = ["dr-orchestrator", "dr-clone"]
}}'''

    @staticmethod
    def _generate_network_acl_block(
        tf_name: str, name: str, vpc_tf: str, rules: list[dict]
    ) -> str:
        lines = [
            f'resource "ibm_is_network_acl" "{tf_name}" {{',
            f'  name = "{name}-dr"',
            f"  vpc  = ibm_is_vpc.{vpc_tf}.id",
            '  tags = ["dr-orchestrator", "dr-clone"]',
        ]

        # Inline rules within the ACL resource
        for rule in rules:
            action = rule.get("action", "allow")
            direction = rule.get("direction", "inbound")
            rule_name = rule.get("name", f"{tf_name}-rule")
            source = rule.get("source", "0.0.0.0/0")
            destination = rule.get("destination", "0.0.0.0/0")
            protocol = rule.get("protocol", "all")

            lines.append("")
            lines.append("  rules {")
            lines.append(f'    name        = "{rule_name}"')
            lines.append(f'    action      = "{action}"')
            lines.append(f'    direction   = "{direction}"')
            lines.append(f'    source      = "{source}"')
            lines.append(f'    destination = "{destination}"')

            if protocol == "tcp":
                port_min = rule.get("port_min", 1)
                port_max = rule.get("port_max", 65535)
                lines.append("    tcp {")
                lines.append(f"      port_min = {port_min}")
                lines.append(f"      port_max = {port_max}")
                lines.append("    }")
            elif protocol == "udp":
                port_min = rule.get("port_min", 1)
                port_max = rule.get("port_max", 65535)
                lines.append("    udp {")
                lines.append(f"      port_min = {port_min}")
                lines.append(f"      port_max = {port_max}")
                lines.append("    }")
            elif protocol == "icmp":
                lines.append("    icmp {}")

            lines.append("  }")

        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def _generate_security_group_block(
        tf_name: str, name: str, vpc_tf: str, rules: list[dict]
    ) -> str:
        lines = [
            f'resource "ibm_is_security_group" "{tf_name}" {{',
            f'  name = "{name}-dr"',
            f"  vpc  = ibm_is_vpc.{vpc_tf}.id",
            '  tags = ["dr-orchestrator", "dr-clone"]',
            "}",
        ]
        # Generate rules
        for j, rule in enumerate(rules):
            direction = rule.get("direction", "inbound")
            protocol = rule.get("protocol", "tcp")
            rule_name = f"{tf_name}_rule_{j}"
            rule_lines = [
                f'resource "ibm_is_security_group_rule" "{rule_name}" {{',
                f"  group     = ibm_is_security_group.{tf_name}.id",
                f'  direction = "{direction}"',
            ]
            if protocol == "tcp":
                port_min = rule.get("port_min", 1)
                port_max = rule.get("port_max", 65535)
                rule_lines.append("  tcp {")
                rule_lines.append(f"    port_min = {port_min}")
                rule_lines.append(f"    port_max = {port_max}")
                rule_lines.append("  }")
            elif protocol == "udp":
                port_min = rule.get("port_min", 1)
                port_max = rule.get("port_max", 65535)
                rule_lines.append("  udp {")
                rule_lines.append(f"    port_min = {port_min}")
                rule_lines.append(f"    port_max = {port_max}")
                rule_lines.append("  }")
            elif protocol == "icmp":
                rule_lines.append("  icmp {}")

            rule_lines.append("}")
            lines.append("")
            lines.extend(rule_lines)

        return "\n".join(lines)

    @staticmethod
    def _generate_load_balancer_block(
        tf_name: str, lb_data: dict, vpc_tf: str, subnet_tfs: list[str]
    ) -> str:
        """Generate Terraform HCL for a load balancer and its listeners, pools, and members."""
        name = lb_data.get("name", f"{tf_name}-lb")
        is_public = lb_data.get("is_public", True)
        lb_type = "public" if is_public else "private"
        profile = lb_data.get("profile", "network-fixed")

        # Subnet references — map source subnet IDs to Terraform refs
        subnet_refs = ", ".join(
            f"ibm_is_subnet.{st}.id" for st in subnet_tfs
        ) if subnet_tfs else "ibm_is_subnet.dr_subnet_0.id"

        lines = [
            f'resource "ibm_is_lb" "{tf_name}" {{',
            f'  name    = "{name}-dr"',
            f"  subnets = [{subnet_refs}]",
            f'  type    = "{lb_type}"',
            f'  profile = "{profile}"',
            '  tags    = ["dr-orchestrator", "dr-clone"]',
            "}",
        ]

        # Pools
        pools = lb_data.get("pools", [])
        pool_tf_names = []
        for j, pool in enumerate(pools):
            pool_tf = f"{tf_name}_pool_{j}"
            pool_tf_names.append(pool_tf)
            pool_name = pool.get("name", f"{tf_name}-pool-{j}")
            algorithm = pool.get("algorithm", "round_robin")
            protocol = pool.get("protocol", "http")
            health_monitor = pool.get("health_monitor", {})
            hm_type = health_monitor.get("type", "http")
            hm_port = health_monitor.get("port", 80)

            lines.append("")
            lines.append(f'resource "ibm_is_lb_pool" "{pool_tf}" {{')
            lines.append(f'  name           = "{pool_name}-dr"')
            lines.append(f"  lb             = ibm_is_lb.{tf_name}.id")
            lines.append(f'  algorithm      = "{algorithm}"')
            lines.append(f'  protocol       = "{protocol}"')
            lines.append("  health_delay   = 5")
            lines.append("  health_retries = 2")
            lines.append("  health_timeout = 2")
            lines.append(f'  health_type    = "{hm_type}"')
            lines.append(f"  health_monitoring_port = {hm_port}")
            lines.append("}")

            # Pool members
            members = pool.get("members", [])
            for k, member in enumerate(members):
                member_tf = f"{pool_tf}_member_{k}"
                port = member.get("port", 8080)
                target_id = member.get("target", {}).get("id", "")
                lines.append("")
                lines.append(f'resource "ibm_is_lb_pool_member" "{member_tf}" {{')
                lines.append(f"  lb        = ibm_is_lb.{tf_name}.id")
                lines.append(f"  pool      = ibm_is_lb_pool.{pool_tf}.pool_id")
                lines.append(f"  port      = {port}")
                lines.append(f"  # Original target instance: {target_id}")
                lines.append("  # TODO: Update target_address to DR instance private IP")
                lines.append('  target_address = "10.240.0.1"  # placeholder')
                lines.append("}")

        # Listeners
        listeners = lb_data.get("listeners", [])
        for j, listener in enumerate(listeners):
            listener_tf = f"{tf_name}_listener_{j}"
            port = listener.get("port", 443)
            protocol = listener.get("protocol", "http")
            # Reference the first pool if available
            default_pool_ref = (
                f"ibm_is_lb_pool.{pool_tf_names[0]}.pool_id"
                if pool_tf_names
                else "null"
            )

            lines.append("")
            lines.append(f'resource "ibm_is_lb_listener" "{listener_tf}" {{')
            lines.append(f"  lb           = ibm_is_lb.{tf_name}.id")
            lines.append(f"  port         = {port}")
            lines.append(f'  protocol     = "{protocol}"')
            lines.append(f"  default_pool = {default_pool_ref}")
            lines.append("}")

        return "\n".join(lines)

    @staticmethod
    def _generate_vpn_gateway_block(
        tf_name: str, vpn_data: dict, vpc_tf: str, subnet_tf: str
    ) -> str:
        """Generate Terraform HCL for a VPN gateway and its connections."""
        name = vpn_data.get("name", f"{tf_name}-vpn")
        mode = vpn_data.get("mode", "route")

        lines = [
            f'resource "ibm_is_vpn_gateway" "{tf_name}" {{',
            f'  name   = "{name}-dr"',
            f"  subnet = ibm_is_subnet.{subnet_tf}.id",
            f'  mode   = "{mode}"',
            '  tags   = ["dr-orchestrator", "dr-clone"]',
            "}",
        ]

        # Connections
        connections = vpn_data.get("connections", [])
        for j, conn in enumerate(connections):
            conn_tf = f"{tf_name}_conn_{j}"
            conn_name = conn.get("name", f"{tf_name}-conn-{j}")
            peer_address = conn.get("peer_address", "0.0.0.0")
            local_cidrs = conn.get("local_cidrs", [])
            peer_cidrs = conn.get("peer_cidrs", [])

            lines.append("")
            lines.append(f'resource "ibm_is_vpn_gateway_connection" "{conn_tf}" {{')
            lines.append(f'  name          = "{conn_name}-dr"')
            lines.append(f"  vpn_gateway   = ibm_is_vpn_gateway.{tf_name}.id")
            lines.append(f'  peer_address  = "{peer_address}"')
            lines.append(f"  preshared_key = var.vpn_preshared_key_{tf_name}  # set via variable")

            if local_cidrs:
                cidrs_str = ", ".join(f'"{c}"' for c in local_cidrs)
                lines.append(f"  local_cidrs   = [{cidrs_str}]")

            if peer_cidrs:
                cidrs_str = ", ".join(f'"{c}"' for c in peer_cidrs)
                lines.append(f"  peer_cidrs    = [{cidrs_str}]")

            lines.append("}")

        return "\n".join(lines)

    @staticmethod
    def _generate_floating_ip_block(
        tf_name: str, fip_data: dict, target_instance_tf: str | None
    ) -> str:
        """Generate Terraform HCL for a floating IP."""
        name = fip_data.get("name", f"{tf_name}-fip")
        zone = fip_data.get("zone", {}).get("name", "")

        lines = [
            f'resource "ibm_is_floating_ip" "{tf_name}" {{',
            f'  name = "{name}-dr"',
        ]

        if zone:
            lines.append(f'  zone = "{zone}"')

        if target_instance_tf:
            lines.append(
                f"  target = ibm_is_instance.{target_instance_tf}"
                f".primary_network_interface[0].id"
            )
        else:
            lines.append("  # No target instance — assign manually after recovery")

        lines.append('  tags = ["dr-orchestrator", "dr-clone"]')
        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def _generate_public_gateway_block(
        tf_name: str, gw_data: dict, vpc_tf: str, zone: str
    ) -> str:
        """Generate Terraform HCL for a public gateway."""
        name = gw_data.get("name", f"{tf_name}-pgw")

        lines = [
            f'resource "ibm_is_public_gateway" "{tf_name}" {{',
            f'  name = "{name}-dr"',
            f"  vpc  = ibm_is_vpc.{vpc_tf}.id",
            f'  zone = "{zone}"',
            '  tags = ["dr-orchestrator", "dr-clone"]',
            "}",
        ]
        return "\n".join(lines)
