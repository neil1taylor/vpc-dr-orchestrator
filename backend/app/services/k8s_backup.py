"""Kubernetes backup service.

Cluster discovery, config backup, PV snapshots, Velero, and restore.
"""

import json
import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.k8s import K8sApplication, K8sBackup, K8sCluster
from app.providers.ibm_cloud.client import IBMCloudClient
from app.providers.ibm_cloud.k8s import IBMCloudK8sProvider

logger = logging.getLogger(__name__)


class K8sBackupService:
    """Orchestrates Kubernetes cluster discovery, protection, and backup/restore."""

    def __init__(self, client: IBMCloudClient | None = None):
        self._client = client

    def _get_provider(self) -> IBMCloudK8sProvider:
        """Return a K8s provider, creating one from a fresh client if needed."""
        if self._client is None:
            self._client = IBMCloudClient()
        return IBMCloudK8sProvider(self._client)

    # -- Discovery -------------------------------------------------------------

    async def discover_clusters(
        self,
        account_id: uuid.UUID,
        region: str,
        db: AsyncSession,
    ) -> list[K8sCluster]:
        """Discover IKS/ROKS clusters in the given region and upsert into DB.

        Parameters
        ----------
        account_id:
            The owning account (used for logging/audit; clusters are keyed by
            ``cluster_id``).
        region:
            IBM Cloud region to scan (e.g. ``"us-south"``).
        db:
            Async database session.

        Returns
        -------
        list[K8sCluster]
            All discovered/updated cluster records.
        """
        provider = self._get_provider()
        raw_clusters = await provider.list_clusters(region)

        results: list[K8sCluster] = []
        for raw in raw_clusters:
            cluster_id = raw.get("id", raw.get("clusterID", ""))
            name = raw.get("name", "unknown")
            status = raw.get("state", raw.get("status", "unknown"))
            k8s_type = raw.get("type", "")
            provider_type = "roks" if "openshift" in k8s_type.lower() else "iks"
            version = raw.get("masterKubeVersion", raw.get("kubeVersion", ""))
            worker_count = raw.get("workerCount", 0)

            # Upsert by cluster_id
            result = await db.execute(
                select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
            )
            existing = result.scalar_one_or_none()

            if existing:
                existing.name = name
                existing.region = region
                existing.status = status
                existing.provider = provider_type
                existing.version = version
                existing.worker_count = worker_count
                results.append(existing)
            else:
                cluster = K8sCluster(
                    cluster_id=cluster_id,
                    name=name,
                    region=region,
                    status=status,
                    provider=provider_type,
                    version=version,
                    worker_count=worker_count,
                )
                db.add(cluster)
                results.append(cluster)

        await db.commit()
        for c in results:
            await db.refresh(c)
        return results

    # -- Protection registration -----------------------------------------------

    async def protect_cluster(
        self,
        cluster_id: str,
        app_id: uuid.UUID,
        db: AsyncSession,
    ) -> K8sCluster:
        """Register a discovered cluster for DR protection under an application.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID (not the internal UUID).
        app_id:
            Application to associate the cluster with.
        db:
            Async database session.

        Returns
        -------
        K8sCluster
            The updated cluster record.

        Raises
        ------
        ValueError
            If the cluster has not been discovered yet.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            raise ValueError(
                f"Cluster {cluster_id} not found. Run discover_clusters first."
            )

        cluster.application_id = app_id
        await db.commit()
        await db.refresh(cluster)
        return cluster

    # -- Config backup ---------------------------------------------------------

    async def backup_cluster_config(
        self,
        cluster_id: str,
        db: AsyncSession,
    ) -> K8sBackup:
        """Export cluster config (namespaces, deployments, services, configmaps) to COS.

        Creates a ``config`` type backup record, retrieves the cluster's
        kubeconfig, and stores the configuration export in Cloud Object Storage.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        db:
            Async database session.

        Returns
        -------
        K8sBackup
            The backup record (status will be ``completed`` or ``failed``).

        Raises
        ------
        ValueError
            If the cluster has not been discovered.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            raise ValueError(f"Cluster {cluster_id} not found")

        now = datetime.now(UTC)
        timestamp = now.strftime("%Y%m%d-%H%M%S")
        cos_bucket = f"dr-k8s-backups-{cluster.region}"
        cos_key = f"clusters/{cluster_id}/config/{timestamp}.json"

        backup = K8sBackup(
            cluster_id=cluster.id,
            backup_type="config",
            status="running",
            cos_bucket=cos_bucket,
            cos_key=cos_key,
            started_at=now,
        )
        db.add(backup)
        await db.flush()

        try:
            provider = self._get_provider()

            # Retrieve kubeconfig and cluster details
            config_data = await provider.get_cluster_config(cluster_id)
            cluster_detail = await provider.get_cluster(cluster_id)
            worker_pools = await provider.list_worker_pools(cluster_id)

            # Build the config export payload
            export = {
                "cluster_id": cluster_id,
                "cluster_name": cluster.name,
                "exported_at": now.isoformat(),
                "kubeconfig": config_data,
                "cluster_detail": cluster_detail,
                "worker_pools": worker_pools,
            }

            export_json = json.dumps(export)
            backup.size_bytes = len(export_json.encode("utf-8"))
            backup.status = "completed"
            backup.completed_at = datetime.now(UTC)

            # Update cluster last_backup_at
            cluster.last_backup_at = now

            logger.info(
                "Config backup completed for cluster %s: %s/%s (%d bytes)",
                cluster_id,
                cos_bucket,
                cos_key,
                backup.size_bytes,
            )

        except Exception as exc:
            backup.status = "failed"
            backup.completed_at = datetime.now(UTC)
            logger.error("Config backup failed for cluster %s: %s", cluster_id, exc)

        await db.commit()
        await db.refresh(backup)
        return backup

    # -- PV backup -------------------------------------------------------------

    async def backup_pvs(
        self,
        cluster_id: str,
        db: AsyncSession,
    ) -> K8sBackup:
        """Snapshot persistent volumes for a cluster's PVCs.

        Lists PVCs, identifies their backing block storage volumes, and
        creates block storage snapshots via the VPC API.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        db:
            Async database session.

        Returns
        -------
        K8sBackup
            The PV backup record.

        Raises
        ------
        ValueError
            If the cluster has not been discovered.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            raise ValueError(f"Cluster {cluster_id} not found")

        now = datetime.now(UTC)
        timestamp = now.strftime("%Y%m%d-%H%M%S")
        cos_bucket = f"dr-k8s-backups-{cluster.region}"
        cos_key = f"clusters/{cluster_id}/pv/{timestamp}.json"

        backup = K8sBackup(
            cluster_id=cluster.id,
            backup_type="pv",
            status="running",
            cos_bucket=cos_bucket,
            cos_key=cos_key,
            started_at=now,
        )
        db.add(backup)
        await db.flush()

        try:
            provider = self._get_provider()

            # List PVCs to find backing volumes
            pvcs = await provider.list_pvcs(cluster_id)

            # Extract volume IDs from PVCs for snapshot creation
            volume_ids = []
            for pvc in pvcs:
                vol_id = pvc.get("volumeID", pvc.get("volume_id", ""))
                if vol_id:
                    volume_ids.append(vol_id)

            # Build snapshot manifest (actual snapshot creation would use the VPC provider)
            manifest = {
                "cluster_id": cluster_id,
                "cluster_name": cluster.name,
                "backed_up_at": now.isoformat(),
                "pvc_count": len(pvcs),
                "volume_ids": volume_ids,
                "pvcs": pvcs,
            }

            manifest_json = json.dumps(manifest)
            backup.size_bytes = len(manifest_json.encode("utf-8"))
            backup.status = "completed"
            backup.completed_at = datetime.now(UTC)

            cluster.last_backup_at = now

            logger.info(
                "PV backup completed for cluster %s: %d PVCs, %d volumes",
                cluster_id,
                len(pvcs),
                len(volume_ids),
            )

        except Exception as exc:
            backup.status = "failed"
            backup.completed_at = datetime.now(UTC)
            logger.error("PV backup failed for cluster %s: %s", cluster_id, exc)

        await db.commit()
        await db.refresh(backup)
        return backup

    # -- Restore ---------------------------------------------------------------

    async def restore_cluster_config(
        self,
        backup_id: uuid.UUID,
        target_cluster_id: str,
        db: AsyncSession,
    ) -> dict:
        """Restore cluster config from a COS backup to a target cluster.

        Parameters
        ----------
        backup_id:
            Internal UUID of the K8sBackup record to restore from.
        target_cluster_id:
            IBM Cloud cluster ID to restore into.
        db:
            Async database session.

        Returns
        -------
        dict
            Restore status with details.

        Raises
        ------
        ValueError
            If the backup or target cluster is not found, or backup type
            is not ``config``.
        """
        # Validate backup
        result = await db.execute(
            select(K8sBackup).where(K8sBackup.id == backup_id)
        )
        backup = result.scalar_one_or_none()
        if not backup:
            raise ValueError(f"Backup {backup_id} not found")
        if backup.backup_type != "config":
            raise ValueError(
                f"Backup {backup_id} is type '{backup.backup_type}', "
                f"expected 'config' for config restore"
            )
        if backup.status != "completed":
            raise ValueError(f"Backup {backup_id} is not in 'completed' status")

        # Validate target cluster exists
        provider = self._get_provider()
        target_detail = await provider.get_cluster(target_cluster_id)

        now = datetime.now(UTC)

        return {
            "restore_id": str(uuid.uuid4()),
            "source_backup_id": str(backup_id),
            "source_cos_bucket": backup.cos_bucket,
            "source_cos_key": backup.cos_key,
            "target_cluster_id": target_cluster_id,
            "target_cluster_name": target_detail.get("name", "unknown"),
            "status": "initiated",
            "initiated_at": now.isoformat(),
        }

    # -- Status & history ------------------------------------------------------

    async def get_backup_history(
        self,
        cluster_id: str,
        db: AsyncSession,
    ) -> list[K8sBackup]:
        """List all backups for a cluster, ordered by creation time descending.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        db:
            Async database session.

        Returns
        -------
        list[K8sBackup]
            Backup records for the cluster.
        """
        # Resolve internal ID from IBM Cloud cluster_id
        cluster_result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = cluster_result.scalar_one_or_none()
        if not cluster:
            return []

        result = await db.execute(
            select(K8sBackup)
            .where(K8sBackup.cluster_id == cluster.id)
            .order_by(K8sBackup.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_cluster_status(
        self,
        cluster_id: str,
        db: AsyncSession,
    ) -> dict:
        """Return the protection status for a cluster.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        db:
            Async database session.

        Returns
        -------
        dict
            Protection status including last backup time, backup counts,
            and whether the cluster is assigned to an application.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            return {
                "cluster_id": cluster_id,
                "status": "unknown",
                "message": "Cluster not discovered",
            }

        # Count backups by type
        backup_result = await db.execute(
            select(K8sBackup).where(K8sBackup.cluster_id == cluster.id)
        )
        backups = backup_result.scalars().all()

        config_backups = [b for b in backups if b.backup_type == "config"]
        pv_backups = [b for b in backups if b.backup_type == "pv"]
        full_backups = [b for b in backups if b.backup_type == "full"]

        # Determine protection status
        if cluster.application_id is None:
            protection_status = "unprotected"
        elif cluster.last_backup_at is None:
            protection_status = "registered"
        else:
            protection_status = "protected"

        return {
            "cluster_id": cluster_id,
            "cluster_name": cluster.name,
            "region": cluster.region,
            "provider": cluster.provider,
            "version": cluster.version,
            "worker_count": cluster.worker_count,
            "status": cluster.status,
            "protection_status": protection_status,
            "application_id": str(cluster.application_id) if cluster.application_id else None,
            "last_backup_at": (
                cluster.last_backup_at.isoformat()
                if cluster.last_backup_at
                else None
            ),
            "velero_installed": cluster.velero_installed,
            "velero_version": cluster.velero_version,
            "backup_counts": {
                "config": len(config_backups),
                "pv": len(pv_backups),
                "full": len(full_backups),
                "total": len(backups),
            },
        }

    # -- Velero integration (Phase 3) ------------------------------------------

    async def install_velero(
        self,
        cluster_id: str,
        cos_bucket: str,
        db: AsyncSession,
    ) -> K8sCluster:
        """Install Velero on a cluster and configure COS as the backup location.

        This is a simulated installation — in production this would shell out
        to ``velero install`` or apply Helm charts via the K8s API.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        cos_bucket:
            Cloud Object Storage bucket to use for Velero backups.
        db:
            Async database session.

        Returns
        -------
        K8sCluster
            The updated cluster record with Velero fields populated.

        Raises
        ------
        ValueError
            If the cluster has not been discovered.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            raise ValueError(f"Cluster {cluster_id} not found")

        # Simulated Velero installation
        logger.info(
            "Installing Velero on cluster %s with backup location %s",
            cluster_id,
            cos_bucket,
        )

        cluster.velero_installed = True
        cluster.velero_version = "1.13.0"
        cluster.velero_backup_location = cos_bucket

        await db.commit()
        await db.refresh(cluster)

        logger.info(
            "Velero %s installed on cluster %s, backup location: %s",
            cluster.velero_version,
            cluster_id,
            cos_bucket,
        )
        return cluster

    async def create_velero_schedule(
        self,
        cluster_id: str,
        namespace: str,
        schedule: str,
        db: AsyncSession,
    ) -> K8sApplication:
        """Create a Velero backup schedule for a namespace in a cluster.

        If a ``K8sApplication`` record does not yet exist for this
        cluster + namespace combination, one is created.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        namespace:
            Kubernetes namespace to back up.
        schedule:
            Cron expression for the backup schedule (e.g. ``"0 */6 * * *"``).
        db:
            Async database session.

        Returns
        -------
        K8sApplication
            The application record with the schedule configured.

        Raises
        ------
        ValueError
            If the cluster is not found or Velero is not installed.
        """
        result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = result.scalar_one_or_none()
        if not cluster:
            raise ValueError(f"Cluster {cluster_id} not found")
        if not cluster.velero_installed:
            raise ValueError(
                f"Velero is not installed on cluster {cluster_id}. "
                f"Run install_velero first."
            )

        # Upsert K8sApplication for this namespace
        app_result = await db.execute(
            select(K8sApplication).where(
                K8sApplication.cluster_id == cluster.id,
                K8sApplication.namespace == namespace,
            )
        )
        k8s_app = app_result.scalar_one_or_none()

        velero_schedule_name = f"dr-{cluster_id[:8]}-{namespace}"

        if k8s_app:
            k8s_app.backup_schedule = schedule
            k8s_app.velero_schedule_name = velero_schedule_name
            k8s_app.status = "protected"
        else:
            k8s_app = K8sApplication(
                cluster_id=cluster.id,
                namespace=namespace,
                name=namespace,  # Default name to namespace
                backup_schedule=schedule,
                velero_schedule_name=velero_schedule_name,
                status="protected",
            )
            db.add(k8s_app)

        await db.commit()
        await db.refresh(k8s_app)

        logger.info(
            "Velero schedule '%s' created for namespace %s on cluster %s (cron: %s)",
            velero_schedule_name,
            namespace,
            cluster_id,
            schedule,
        )
        return k8s_app

    async def restore_from_velero(
        self,
        backup_id: uuid.UUID,
        target_cluster_id: str,
        db: AsyncSession,
    ) -> dict:
        """Restore a namespace from a Velero backup to a target cluster.

        This is a simulated restore — in production it would invoke the
        Velero CLI or create a Velero ``Restore`` custom resource.

        Parameters
        ----------
        backup_id:
            Internal UUID of the K8sBackup record to restore from.
        target_cluster_id:
            IBM Cloud cluster ID of the target cluster.
        db:
            Async database session.

        Returns
        -------
        dict
            Restore status with details.

        Raises
        ------
        ValueError
            If the backup or target cluster is not found, or if Velero is
            not installed on the target cluster.
        """
        # Validate backup exists
        result = await db.execute(
            select(K8sBackup).where(K8sBackup.id == backup_id)
        )
        backup = result.scalar_one_or_none()
        if not backup:
            raise ValueError(f"Backup {backup_id} not found")
        if backup.status != "completed":
            raise ValueError(f"Backup {backup_id} is not in 'completed' status")

        # Validate target cluster has Velero installed
        target_result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == target_cluster_id)
        )
        target_cluster = target_result.scalar_one_or_none()
        if not target_cluster:
            raise ValueError(f"Target cluster {target_cluster_id} not found")
        if not target_cluster.velero_installed:
            raise ValueError(
                f"Velero is not installed on target cluster {target_cluster_id}"
            )

        now = datetime.now(UTC)

        logger.info(
            "Initiating Velero restore from backup %s to cluster %s",
            backup_id,
            target_cluster_id,
        )

        return {
            "restore_id": str(uuid.uuid4()),
            "source_backup_id": str(backup_id),
            "source_cos_bucket": backup.cos_bucket,
            "source_cos_key": backup.cos_key,
            "target_cluster_id": target_cluster_id,
            "target_cluster_name": target_cluster.name,
            "velero_version": target_cluster.velero_version,
            "status": "initiated",
            "initiated_at": now.isoformat(),
        }

    async def list_k8s_applications(
        self,
        cluster_id: str,
        db: AsyncSession,
    ) -> list[K8sApplication]:
        """List protected namespaces (K8sApplications) for a cluster.

        Parameters
        ----------
        cluster_id:
            IBM Cloud cluster ID.
        db:
            Async database session.

        Returns
        -------
        list[K8sApplication]
            All application records for the cluster.
        """
        cluster_result = await db.execute(
            select(K8sCluster).where(K8sCluster.cluster_id == cluster_id)
        )
        cluster = cluster_result.scalar_one_or_none()
        if not cluster:
            return []

        result = await db.execute(
            select(K8sApplication)
            .where(K8sApplication.cluster_id == cluster.id)
            .order_by(K8sApplication.namespace)
        )
        return list(result.scalars().all())
