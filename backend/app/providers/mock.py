"""Mock VPC provider for development and testing.

Generates realistic fake VPC resources with deterministic seeding
so repeated scans return consistent data.
"""

import hashlib
import random
import uuid
from datetime import UTC


def _seed(key: str) -> random.Random:
    """Create a seeded Random instance for deterministic output."""
    h = hashlib.sha256(key.encode()).digest()
    seed_val = int.from_bytes(h[:8], "big")
    return random.Random(seed_val)


_PROFILES = ["bx2-2x8", "bx2-4x16", "bx2-8x32", "cx2-2x4", "cx2-4x8", "mx2-2x16"]
_IMAGES = ["ibm-ubuntu-22-04-4-minimal-amd64-3", "ibm-redhat-9-2-minimal-amd64-2"]
_ZONES = {
    "us-south": ["us-south-1", "us-south-2", "us-south-3"],
    "us-east": ["us-east-1", "us-east-2", "us-east-3"],
    "eu-gb": ["eu-gb-1", "eu-gb-2", "eu-gb-3"],
    "eu-de": ["eu-de-1", "eu-de-2", "eu-de-3"],
    "jp-tok": ["jp-tok-1", "jp-tok-2", "jp-tok-3"],
    "au-syd": ["au-syd-1", "au-syd-2", "au-syd-3"],
}

_VPC_NAMES = [
    ("prod-vpc", "10.240.0.0/16"),
    ("staging-vpc", "10.241.0.0/16"),
    ("dev-vpc", "10.242.0.0/16"),
]

_SERVER_ROLES = [
    ("web-server", "bx2-2x8"),
    ("app-server", "bx2-4x16"),
    ("api-server", "cx2-4x8"),
    ("db-primary", "mx2-2x16"),
    ("db-replica", "mx2-2x16"),
    ("cache-server", "cx2-2x4"),
    ("worker", "bx2-2x8"),
    ("bastion", "bx2-2x8"),
]


class MockVPCProvider:
    """Generates realistic fake VPC resources for dev/test."""

    async def list_vpcs(self, region: str) -> list[dict]:
        rng = _seed(f"vpcs-{region}")
        zones = _ZONES.get(region, ["zone-1", "zone-2", "zone-3"])
        count = rng.randint(2, 3)
        vpcs = []
        for i in range(count):
            name, cidr = _VPC_NAMES[i]
            vpc_id = str(uuid.UUID(int=rng.getrandbits(128)))
            vpcs.append(
                {
                    "id": vpc_id,
                    "crn": (f"crn:v1:bluemix:public:is:{region}:a/mock-account::vpc:{vpc_id}"),
                    "name": name,
                    "status": "available",
                    "default_network_acl": {"id": str(uuid.UUID(int=rng.getrandbits(128)))},
                    "default_security_group": {"id": str(uuid.UUID(int=rng.getrandbits(128)))},
                    "resource_group": {"id": "mock-rg-001"},
                    "classic_access": False,
                    "address_prefixes": [{"cidr": cidr, "zone": {"name": zones[0]}}],
                }
            )
        return vpcs

    async def list_instances(self, region: str, vpc_id: str | None = None) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        if vpc_id:
            vpcs = [v for v in vpcs if v["id"] == vpc_id]

        instances = []
        for vpc in vpcs:
            rng = _seed(f"instances-{region}-{vpc['id']}")
            zones = _ZONES.get(region, ["zone-1", "zone-2", "zone-3"])
            count = rng.randint(4, 8)
            roles = rng.sample(_SERVER_ROLES, min(count, len(_SERVER_ROLES)))
            for j in range(count):
                role_name, profile = roles[j % len(roles)]
                inst_id = str(uuid.UUID(int=rng.getrandbits(128)))
                zone = rng.choice(zones)
                image = rng.choice(_IMAGES)
                instances.append(
                    {
                        "id": inst_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}:a/mock-account::instance:{inst_id}"
                        ),
                        "name": f"{vpc['name']}-{role_name}-{j + 1:02d}",
                        "status": "running",
                        "profile": {"name": profile},
                        "vpc": {"id": vpc["id"], "name": vpc["name"]},
                        "zone": {"name": zone},
                        "image": {"id": "mock-image", "name": image},
                        "primary_network_interface": {
                            "id": str(uuid.UUID(int=rng.getrandbits(128))),
                            "primary_ip": {
                                "address": f"10.240.{rng.randint(0, 255)}.{rng.randint(2, 254)}"
                            },
                            "subnet": {"id": str(uuid.UUID(int=rng.getrandbits(128)))},
                        },
                        "memory": int(profile.split("-")[1].split("x")[1]),
                        "vcpu": {"count": int(profile.split("-")[1].split("x")[0])},
                        "boot_volume_attachment": {
                            "volume": {
                                "id": str(uuid.UUID(int=rng.getrandbits(128))),
                                "name": f"{vpc['name']}-{role_name}-{j + 1:02d}-boot",
                            }
                        },
                    }
                )
        return instances

    async def list_subnets(self, region: str, vpc_id: str | None = None) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        if vpc_id:
            vpcs = [v for v in vpcs if v["id"] == vpc_id]

        subnets = []
        for vpc in vpcs:
            rng = _seed(f"subnets-{region}-{vpc['id']}")
            zones = _ZONES.get(region, ["zone-1", "zone-2", "zone-3"])
            count = rng.randint(2, 3)
            for j in range(count):
                sub_id = str(uuid.UUID(int=rng.getrandbits(128)))
                zone = zones[j % len(zones)]
                third_octet = 64 * j
                subnets.append(
                    {
                        "id": sub_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}:a/mock-account::subnet:{sub_id}"
                        ),
                        "name": f"{vpc['name']}-subnet-{zone}",
                        "status": "available",
                        "vpc": {"id": vpc["id"], "name": vpc["name"]},
                        "zone": {"name": zone},
                        "ipv4_cidr_block": f"10.240.{third_octet}.0/24",
                        "available_ipv4_address_count": rng.randint(200, 250),
                        "total_ipv4_address_count": 256,
                    }
                )
        return subnets

    async def list_volumes(self, region: str) -> list[dict]:
        instances = await self.list_instances(region)
        rng = _seed(f"volumes-{region}")
        volumes = []

        for inst in instances:
            # Boot volume
            boot_vol = inst["boot_volume_attachment"]["volume"]
            volumes.append(
                {
                    "id": boot_vol["id"],
                    "crn": (
                        f"crn:v1:bluemix:public:is:{region}:a/mock-account::volume:{boot_vol['id']}"
                    ),
                    "name": boot_vol["name"],
                    "status": "available",
                    "capacity": 100,
                    "iops": 3000,
                    "profile": {"name": "general-purpose"},
                    "zone": {"name": inst["zone"]["name"]},
                    "attachment_state": "attached",
                    "volume_attachments": [{"instance": {"id": inst["id"], "name": inst["name"]}}],
                }
            )

            # ~50% chance of a data volume
            if rng.random() < 0.5:
                data_id = str(uuid.UUID(int=rng.getrandbits(128)))
                capacity = rng.choice([250, 500, 1000, 2000])
                volumes.append(
                    {
                        "id": data_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}:a/mock-account::volume:{data_id}"
                        ),
                        "name": f"{inst['name']}-data",
                        "status": "available",
                        "capacity": capacity,
                        "iops": rng.choice([3000, 5000, 10000]),
                        "profile": {"name": "general-purpose"},
                        "zone": {"name": inst["zone"]["name"]},
                        "attachment_state": "attached",
                        "volume_attachments": [
                            {"instance": {"id": inst["id"], "name": inst["name"]}}
                        ],
                    }
                )

        return volumes

    async def list_security_groups(self, region: str, vpc_id: str | None = None) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        if vpc_id:
            vpcs = [v for v in vpcs if v["id"] == vpc_id]

        groups = []
        for vpc in vpcs:
            rng = _seed(f"sgs-{region}-{vpc['id']}")
            sg_templates = [
                (
                    "web-sg",
                    [
                        {
                            "direction": "inbound",
                            "protocol": "tcp",
                            "port_min": 443,
                            "port_max": 443,
                        },
                        {"direction": "inbound", "protocol": "tcp", "port_min": 80, "port_max": 80},
                    ],
                ),
                (
                    "app-sg",
                    [
                        {
                            "direction": "inbound",
                            "protocol": "tcp",
                            "port_min": 8080,
                            "port_max": 8080,
                        },
                    ],
                ),
                (
                    "db-sg",
                    [
                        {
                            "direction": "inbound",
                            "protocol": "tcp",
                            "port_min": 5432,
                            "port_max": 5432,
                        },
                    ],
                ),
            ]
            count = rng.randint(2, 3)
            for j in range(count):
                sg_id = str(uuid.UUID(int=rng.getrandbits(128)))
                name, rules = sg_templates[j]
                groups.append(
                    {
                        "id": sg_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}"
                            f":a/mock-account::security-group:{sg_id}"
                        ),
                        "name": f"{vpc['name']}-{name}",
                        "vpc": {"id": vpc["id"], "name": vpc["name"]},
                        "rules": rules,
                    }
                )
        return groups

    async def create_snapshot(self, volume_id: str) -> dict:
        snap_id = str(uuid.uuid4())
        from datetime import datetime

        return {
            "id": snap_id,
            "crn": f"crn:v1:bluemix:public:is:us-south:a/mock-account::snapshot:{snap_id}",
            "name": f"snapshot-{volume_id[:8]}",
            "status": "available",
            "size_gb": _seed(f"snap-size-{volume_id}").randint(50, 500),
            "captured_at": datetime.now(UTC).isoformat(),
            "source_volume": {"id": volume_id},
        }

    async def list_snapshots(self, region: str) -> list[dict]:
        from datetime import datetime, timedelta

        volumes = await self.list_volumes(region)
        snapshots = []
        now = datetime.now(UTC)
        for vol in volumes:
            rng = _seed(f"snapshots-{region}-{vol['id']}")
            for age_hours in [2, 26, 50]:
                snap_id = str(uuid.UUID(int=rng.getrandbits(128)))
                captured = now - timedelta(hours=age_hours)
                snapshots.append(
                    {
                        "id": snap_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}:a/mock-account::snapshot:{snap_id}"
                        ),
                        "name": f"snap-{vol['name']}-{age_hours}h",
                        "status": "available",
                        "size_gb": vol.get("capacity", 100),
                        "captured_at": captured.isoformat(),
                        "source_volume": {"id": vol["id"]},
                        "region": region,
                    }
                )
        return snapshots

    async def get_snapshot(self, snapshot_id: str) -> dict:
        from datetime import datetime

        return {
            "id": snapshot_id,
            "crn": f"crn:v1:bluemix:public:is:us-south:a/mock-account::snapshot:{snapshot_id}",
            "name": f"snapshot-{snapshot_id[:8]}",
            "status": "available",
            "size_gb": 100,
            "captured_at": datetime.now(UTC).isoformat(),
        }

    async def copy_snapshot_cross_region(self, snapshot_id: str, target_region: str) -> dict:
        from datetime import datetime

        new_id = str(uuid.uuid4())
        return {
            "id": new_id,
            "crn": f"crn:v1:bluemix:public:is:{target_region}:a/mock-account::snapshot:{new_id}",
            "name": f"copy-{snapshot_id[:8]}-to-{target_region}",
            "status": "available",
            "size_gb": 100,
            "captured_at": datetime.now(UTC).isoformat(),
            "source_snapshot": {"id": snapshot_id},
            "region": target_region,
        }

    async def delete_snapshot(self, snapshot_id: str) -> None:
        pass  # No-op for mock

    async def list_network_acls(self, region: str) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        acls = []
        for vpc in vpcs:
            rng = _seed(f"acls-{region}-{vpc['id']}")
            acl_templates = [
                (
                    "default-acl",
                    [
                        {
                            "name": "allow-inbound-all",
                            "action": "allow",
                            "direction": "inbound",
                            "source": "0.0.0.0/0",
                            "destination": "0.0.0.0/0",
                            "protocol": "all",
                        },
                        {
                            "name": "allow-outbound-all",
                            "action": "allow",
                            "direction": "outbound",
                            "source": "0.0.0.0/0",
                            "destination": "0.0.0.0/0",
                            "protocol": "all",
                        },
                    ],
                ),
                (
                    "restricted-acl",
                    [
                        {
                            "name": "allow-inbound-ssh",
                            "action": "allow",
                            "direction": "inbound",
                            "source": "10.0.0.0/8",
                            "destination": "0.0.0.0/0",
                            "protocol": "tcp",
                            "port_min": 22,
                            "port_max": 22,
                        },
                        {
                            "name": "allow-inbound-https",
                            "action": "allow",
                            "direction": "inbound",
                            "source": "0.0.0.0/0",
                            "destination": "0.0.0.0/0",
                            "protocol": "tcp",
                            "port_min": 443,
                            "port_max": 443,
                        },
                        {
                            "name": "deny-inbound-all",
                            "action": "deny",
                            "direction": "inbound",
                            "source": "0.0.0.0/0",
                            "destination": "0.0.0.0/0",
                            "protocol": "all",
                        },
                        {
                            "name": "allow-outbound-all",
                            "action": "allow",
                            "direction": "outbound",
                            "source": "0.0.0.0/0",
                            "destination": "0.0.0.0/0",
                            "protocol": "all",
                        },
                    ],
                ),
            ]
            count = rng.randint(1, 2)
            for j in range(count):
                acl_id = str(uuid.UUID(int=rng.getrandbits(128)))
                name, rules = acl_templates[j]
                acls.append(
                    {
                        "id": acl_id,
                        "crn": (
                            f"crn:v1:bluemix:public:is:{region}"
                            f":a/mock-account::network-acl:{acl_id}"
                        ),
                        "name": f"{vpc['name']}-{name}",
                        "vpc": {"id": vpc["id"], "name": vpc["name"]},
                        "rules": rules,
                    }
                )
        return acls

    async def create_volume_from_snapshot(self, snapshot_id: str, name: str, zone: str) -> dict:
        vol_id = str(uuid.uuid4())
        return {
            "id": vol_id,
            "crn": f"crn:v1:bluemix:public:is:us-south:a/mock-account::volume:{vol_id}",
            "name": name,
            "status": "available",
            "capacity": 100,
            "iops": 3000,
            "profile": {"name": "general-purpose"},
            "zone": {"name": zone},
            "source_snapshot": {"id": snapshot_id},
        }

    async def get_volume(self, volume_id: str) -> dict:
        return {
            "id": volume_id,
            "name": f"vol-{volume_id[:8]}",
            "status": "available",
            "capacity": 100,
            "iops": 3000,
            "profile": {"name": "general-purpose"},
            "zone": {"name": "us-south-1"},
        }

    async def create_instance(
        self,
        name: str,
        profile: str,
        vpc_id: str,
        zone: str,
        subnet_id: str,
        boot_volume_id: str,
        security_group_ids: list[str] | None = None,
    ) -> dict:
        inst_id = str(uuid.uuid4())
        return {
            "id": inst_id,
            "crn": f"crn:v1:bluemix:public:is:us-south:a/mock-account::instance:{inst_id}",
            "name": name,
            "status": "running",
            "profile": {"name": profile},
            "vpc": {"id": vpc_id},
            "zone": {"name": zone},
            "primary_network_interface": {
                "subnet": {"id": subnet_id},
                "primary_ip": {"address": "10.240.0.5"},
            },
            "boot_volume_attachment": {
                "volume": {"id": boot_volume_id},
            },
        }

    async def get_instance(self, instance_id: str) -> dict:
        return {
            "id": instance_id,
            "name": f"inst-{instance_id[:8]}",
            "status": "running",
            "profile": {"name": "bx2-2x8"},
            "vpc": {"id": "mock-vpc"},
            "zone": {"name": "us-south-1"},
        }

    async def list_load_balancers(self, region: str) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        lbs = []
        for vpc in vpcs:
            rng = _seed(f"lbs-{region}-{vpc['id']}")
            instances = await self.list_instances(region, vpc_id=vpc["id"])
            subnets = await self.list_subnets(region, vpc_id=vpc["id"])
            count = rng.randint(1, 2)
            for j in range(count):
                lb_id = str(uuid.UUID(int=rng.getrandbits(128)))
                listener_id = str(uuid.UUID(int=rng.getrandbits(128)))
                pool_id = str(uuid.UUID(int=rng.getrandbits(128)))
                subnet_id = subnets[j % len(subnets)]["id"] if subnets else "mock-subnet"
                target_instance = instances[j % len(instances)] if instances else None
                members = []
                if target_instance:
                    members.append(
                        {
                            "port": 8080,
                            "target": {"id": target_instance["id"]},
                        }
                    )
                lbs.append(
                    {
                        "id": lb_id,
                        "name": f"{vpc['name']}-lb-{'public' if j == 0 else 'private'}",
                        "is_public": j == 0,
                        "status": "active",
                        "subnets": [{"id": subnet_id}],
                        "listeners": [
                            {
                                "id": listener_id,
                                "port": 443 if j == 0 else 8080,
                                "protocol": "https" if j == 0 else "http",
                            }
                        ],
                        "pools": [
                            {
                                "id": pool_id,
                                "name": "backend-pool",
                                "algorithm": "round_robin",
                                "protocol": "http",
                                "health_monitor": {"type": "http", "port": 80},
                                "members": members,
                            }
                        ],
                        "vpc": {"id": vpc["id"]},
                    }
                )
        return lbs

    async def list_vpn_gateways(self, region: str) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        gateways = []
        for vpc in vpcs:
            rng = _seed(f"vpns-{region}-{vpc['id']}")
            subnets = await self.list_subnets(region, vpc_id=vpc["id"])
            subnet_id = subnets[0]["id"] if subnets else "mock-subnet"
            vpn_id = str(uuid.UUID(int=rng.getrandbits(128)))
            conn_id = str(uuid.UUID(int=rng.getrandbits(128)))
            gateways.append(
                {
                    "id": vpn_id,
                    "name": f"{vpc['name']}-vpn",
                    "status": "available",
                    "subnet": {"id": subnet_id},
                    "mode": "route",
                    "connections": [
                        {
                            "id": conn_id,
                            "name": "on-prem",
                            "peer_address": "203.0.113.1",
                            "local_cidrs": ["10.240.0.0/16"],
                            "peer_cidrs": ["192.168.0.0/16"],
                        }
                    ],
                    "vpc": {"id": vpc["id"]},
                }
            )
        return gateways

    async def list_floating_ips(self, region: str) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        zones = _ZONES.get(region, ["zone-1", "zone-2", "zone-3"])
        fips = []
        for vpc in vpcs:
            rng = _seed(f"fips-{region}-{vpc['id']}")
            instances = await self.list_instances(region, vpc_id=vpc["id"])
            count = rng.randint(1, 2)
            for j in range(count):
                fip_id = str(uuid.UUID(int=rng.getrandbits(128)))
                zone = rng.choice(zones)
                target_instance = instances[j % len(instances)] if instances else None
                fip = {
                    "id": fip_id,
                    "name": f"{vpc['name']}-fip-{j}",
                    "address": f"169.48.{rng.randint(1, 254)}.{rng.randint(1, 254)}",
                    "status": "available",
                    "zone": {"name": zone},
                }
                if target_instance:
                    fip["target"] = {
                        "id": target_instance["id"],
                        "resource_type": "network_interface",
                    }
                fips.append(fip)
        return fips

    async def list_public_gateways(self, region: str) -> list[dict]:
        vpcs = await self.list_vpcs(region)
        zones = _ZONES.get(region, ["zone-1", "zone-2", "zone-3"])
        pgws = []
        for vpc in vpcs:
            rng = _seed(f"pgws-{region}-{vpc['id']}")
            zone = rng.choice(zones)
            pgw_id = str(uuid.UUID(int=rng.getrandbits(128)))
            pgws.append(
                {
                    "id": pgw_id,
                    "name": f"{vpc['name']}-pgw",
                    "status": "available",
                    "vpc": {"id": vpc["id"]},
                    "zone": {"name": zone},
                    "floating_ip": {
                        "address": f"169.48.{rng.randint(1, 254)}.{rng.randint(1, 254)}",
                    },
                }
            )
        return pgws

    async def start_instance(self, instance_id: str) -> dict:
        return {"id": instance_id, "status": "running"}

    async def stop_instance(self, instance_id: str) -> dict:
        return {"id": instance_id, "status": "stopped"}
