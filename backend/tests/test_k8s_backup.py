"""Tests for the K8sBackupService — cluster management, backup, restore, and Velero."""

import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.k8s import K8sBackup, K8sCluster
from app.services.k8s_backup import K8sBackupService


@pytest.fixture
async def account(db_session: AsyncSession) -> Account:
    acct = Account(
        name="K8s Account",
        ibm_cloud_account_id=f"test-{uuid.uuid4().hex[:8]}",
        encrypted_api_key="enc",
    )
    db_session.add(acct)
    await db_session.flush()
    return acct


@pytest.fixture
async def application(db_session: AsyncSession, account: Account) -> Application:
    app = Application(
        name="K8sApp",
        tier="critical",
        source_region="us-south",
        target_region="us-east",
        account_id=account.id,
    )
    db_session.add(app)
    await db_session.flush()
    return app


@pytest.fixture
async def cluster(db_session: AsyncSession) -> K8sCluster:
    c = K8sCluster(
        cluster_id="cls-abc-123",
        name="test-cluster",
        region="us-south",
        status="normal",
        provider="iks",
        version="1.28.4",
        worker_count=3,
    )
    db_session.add(c)
    await db_session.flush()
    return c


@pytest.fixture
async def velero_cluster(db_session: AsyncSession) -> K8sCluster:
    c = K8sCluster(
        cluster_id="cls-velero-001",
        name="velero-cluster",
        region="us-south",
        status="normal",
        provider="roks",
        version="4.14.0",
        worker_count=5,
        velero_installed=True,
        velero_version="1.13.0",
        velero_backup_location="dr-velero-backups",
    )
    db_session.add(c)
    await db_session.flush()
    return c


@pytest.fixture
def mock_provider():
    """Create a mock K8s provider for discovery and config operations."""
    provider = AsyncMock()
    provider.list_clusters = AsyncMock(
        return_value=[
            {
                "id": "cls-new-001",
                "name": "discovered-cluster",
                "state": "normal",
                "type": "iks",
                "masterKubeVersion": "1.29.0",
                "workerCount": 4,
            }
        ]
    )
    provider.get_cluster_config = AsyncMock(return_value={"kubeconfig": "test"})
    provider.get_cluster = AsyncMock(
        return_value={
            "id": "cls-abc-123",
            "name": "test-cluster",
            "state": "normal",
        }
    )
    provider.list_worker_pools = AsyncMock(
        return_value=[
            {"name": "default", "workerCount": 3},
        ]
    )
    provider.list_pvcs = AsyncMock(
        return_value=[
            {"name": "data-pvc", "volumeID": "vol-001", "namespace": "default"},
            {"name": "logs-pvc", "volumeID": "vol-002", "namespace": "default"},
        ]
    )
    return provider


@pytest.fixture
def k8s_service(mock_provider) -> K8sBackupService:
    """K8sBackupService with mocked IBM Cloud client and provider."""
    svc = K8sBackupService(client=MagicMock())
    # Patch the _get_provider to return our mock
    svc._get_provider = lambda: mock_provider
    return svc


# -- discover_clusters --------------------------------------------------------


@pytest.mark.asyncio
async def test_discover_clusters_creates_new_records(
    db_session: AsyncSession,
    account: Account,
    k8s_service: K8sBackupService,
):
    clusters = await k8s_service.discover_clusters(
        account_id=account.id,
        region="us-south",
        db=db_session,
    )
    assert len(clusters) == 1
    c = clusters[0]
    assert c.cluster_id == "cls-new-001"
    assert c.name == "discovered-cluster"
    assert c.provider == "iks"
    assert c.version == "1.29.0"
    assert c.id is not None


@pytest.mark.asyncio
async def test_discover_clusters_updates_existing(
    db_session: AsyncSession,
    account: Account,
    k8s_service: K8sBackupService,
    mock_provider,
):
    # Pre-create the cluster
    existing = K8sCluster(
        cluster_id="cls-new-001",
        name="old-name",
        region="us-south",
        status="deploying",
        provider="iks",
        version="1.28.0",
        worker_count=2,
    )
    db_session.add(existing)
    await db_session.flush()

    clusters = await k8s_service.discover_clusters(
        account_id=account.id,
        region="us-south",
        db=db_session,
    )
    assert len(clusters) == 1
    assert clusters[0].name == "discovered-cluster"
    assert clusters[0].status == "normal"
    assert clusters[0].version == "1.29.0"


# -- protect_cluster ----------------------------------------------------------


@pytest.mark.asyncio
async def test_protect_cluster_associates_with_app(
    db_session: AsyncSession,
    application: Application,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    result = await k8s_service.protect_cluster(
        cluster_id=cluster.cluster_id,
        app_id=application.id,
        db=db_session,
    )
    assert result.application_id == application.id


@pytest.mark.asyncio
async def test_protect_cluster_raises_for_unknown_cluster(
    db_session: AsyncSession,
    application: Application,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="not found"):
        await k8s_service.protect_cluster(
            cluster_id="cls-nonexistent",
            app_id=application.id,
            db=db_session,
        )


# -- backup_cluster_config ----------------------------------------------------


@pytest.mark.asyncio
async def test_backup_cluster_config_creates_completed_backup(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    backup = await k8s_service.backup_cluster_config(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert backup.backup_type == "config"
    assert backup.status == "completed"
    assert backup.cos_bucket is not None
    assert backup.cos_key is not None
    assert backup.size_bytes > 0
    assert backup.completed_at is not None


@pytest.mark.asyncio
async def test_backup_cluster_config_raises_for_unknown_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="not found"):
        await k8s_service.backup_cluster_config(
            cluster_id="cls-nonexistent",
            db=db_session,
        )


@pytest.mark.asyncio
async def test_backup_cluster_config_handles_provider_failure(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
    mock_provider,
):
    mock_provider.get_cluster_config.side_effect = RuntimeError("API error")

    backup = await k8s_service.backup_cluster_config(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert backup.status == "failed"
    assert backup.completed_at is not None


# -- backup_pvs ---------------------------------------------------------------


@pytest.mark.asyncio
async def test_backup_pvs_creates_completed_backup(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    backup = await k8s_service.backup_pvs(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert backup.backup_type == "pv"
    assert backup.status == "completed"
    assert backup.size_bytes > 0


@pytest.mark.asyncio
async def test_backup_pvs_raises_for_unknown_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="not found"):
        await k8s_service.backup_pvs(
            cluster_id="cls-nonexistent",
            db=db_session,
        )


# -- restore_cluster_config ---------------------------------------------------


@pytest.mark.asyncio
async def test_restore_cluster_config_returns_status(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    # Create a completed config backup
    backup = await k8s_service.backup_cluster_config(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )

    result = await k8s_service.restore_cluster_config(
        backup_id=backup.id,
        target_cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert result["status"] == "initiated"
    assert result["source_backup_id"] == str(backup.id)
    assert result["target_cluster_id"] == cluster.cluster_id


@pytest.mark.asyncio
async def test_restore_cluster_config_raises_for_nonexistent_backup(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="not found"):
        await k8s_service.restore_cluster_config(
            backup_id=uuid.uuid4(),
            target_cluster_id=cluster.cluster_id,
            db=db_session,
        )


@pytest.mark.asyncio
async def test_restore_cluster_config_raises_for_wrong_backup_type(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    # Create a PV backup (not config)
    backup = await k8s_service.backup_pvs(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    with pytest.raises(ValueError, match="expected 'config'"):
        await k8s_service.restore_cluster_config(
            backup_id=backup.id,
            target_cluster_id=cluster.cluster_id,
            db=db_session,
        )


# -- get_backup_history -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_backup_history_returns_backups(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    await k8s_service.backup_cluster_config(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    await k8s_service.backup_pvs(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )

    history = await k8s_service.get_backup_history(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert len(history) == 2
    types = {b.backup_type for b in history}
    assert "config" in types
    assert "pv" in types


@pytest.mark.asyncio
async def test_get_backup_history_returns_empty_for_unknown_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    history = await k8s_service.get_backup_history(
        cluster_id="cls-nonexistent",
        db=db_session,
    )
    assert history == []


# -- get_cluster_status -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_cluster_status_unprotected(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    status = await k8s_service.get_cluster_status(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert status["cluster_name"] == "test-cluster"
    assert status["protection_status"] == "unprotected"
    assert status["backup_counts"]["total"] == 0


@pytest.mark.asyncio
async def test_get_cluster_status_protected_after_backup(
    db_session: AsyncSession,
    cluster: K8sCluster,
    application: Application,
    k8s_service: K8sBackupService,
):
    # Protect and backup
    await k8s_service.protect_cluster(
        cluster_id=cluster.cluster_id,
        app_id=application.id,
        db=db_session,
    )
    await k8s_service.backup_cluster_config(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )

    status = await k8s_service.get_cluster_status(
        cluster_id=cluster.cluster_id,
        db=db_session,
    )
    assert status["protection_status"] == "protected"
    assert status["backup_counts"]["config"] == 1


@pytest.mark.asyncio
async def test_get_cluster_status_unknown_for_missing_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    status = await k8s_service.get_cluster_status(
        cluster_id="cls-nonexistent",
        db=db_session,
    )
    assert status["status"] == "unknown"


# -- install_velero -----------------------------------------------------------


@pytest.mark.asyncio
async def test_install_velero_updates_cluster(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    result = await k8s_service.install_velero(
        cluster_id=cluster.cluster_id,
        cos_bucket="my-velero-bucket",
        db=db_session,
    )
    assert result.velero_installed is True
    assert result.velero_version == "1.13.0"
    assert result.velero_backup_location == "my-velero-bucket"


@pytest.mark.asyncio
async def test_install_velero_raises_for_unknown_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="not found"):
        await k8s_service.install_velero(
            cluster_id="cls-nonexistent",
            cos_bucket="bucket",
            db=db_session,
        )


# -- create_velero_schedule ---------------------------------------------------


@pytest.mark.asyncio
async def test_create_velero_schedule_creates_k8s_application(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    k8s_app = await k8s_service.create_velero_schedule(
        cluster_id=velero_cluster.cluster_id,
        namespace="production",
        schedule="0 */6 * * *",
        db=db_session,
    )
    assert k8s_app.namespace == "production"
    assert k8s_app.backup_schedule == "0 */6 * * *"
    assert k8s_app.status == "protected"
    assert k8s_app.velero_schedule_name is not None


@pytest.mark.asyncio
async def test_create_velero_schedule_updates_existing_app(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    # First schedule
    await k8s_service.create_velero_schedule(
        cluster_id=velero_cluster.cluster_id,
        namespace="staging",
        schedule="0 */12 * * *",
        db=db_session,
    )
    # Update schedule for same namespace
    updated = await k8s_service.create_velero_schedule(
        cluster_id=velero_cluster.cluster_id,
        namespace="staging",
        schedule="0 */6 * * *",
        db=db_session,
    )
    assert updated.backup_schedule == "0 */6 * * *"


@pytest.mark.asyncio
async def test_create_velero_schedule_raises_without_velero(
    db_session: AsyncSession,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    with pytest.raises(ValueError, match="Velero is not installed"):
        await k8s_service.create_velero_schedule(
            cluster_id=cluster.cluster_id,
            namespace="prod",
            schedule="0 */6 * * *",
            db=db_session,
        )


# -- restore_from_velero ------------------------------------------------------


@pytest.mark.asyncio
async def test_restore_from_velero_returns_status(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    # Create a completed backup on the velero cluster
    backup = K8sBackup(
        cluster_id=velero_cluster.id,
        backup_type="full",
        status="completed",
        cos_bucket="dr-bucket",
        cos_key="backups/test.json",
        size_bytes=1000,
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    db_session.add(backup)
    await db_session.flush()

    result = await k8s_service.restore_from_velero(
        backup_id=backup.id,
        target_cluster_id=velero_cluster.cluster_id,
        db=db_session,
    )
    assert result["status"] == "initiated"
    assert result["target_cluster_name"] == "velero-cluster"


@pytest.mark.asyncio
async def test_restore_from_velero_raises_for_incomplete_backup(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    backup = K8sBackup(
        cluster_id=velero_cluster.id,
        backup_type="full",
        status="running",
        cos_bucket="dr-bucket",
        cos_key="backups/running.json",
        started_at=datetime.now(UTC),
    )
    db_session.add(backup)
    await db_session.flush()

    with pytest.raises(ValueError, match="not in 'completed' status"):
        await k8s_service.restore_from_velero(
            backup_id=backup.id,
            target_cluster_id=velero_cluster.cluster_id,
            db=db_session,
        )


@pytest.mark.asyncio
async def test_restore_from_velero_raises_without_velero_on_target(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    backup = K8sBackup(
        cluster_id=velero_cluster.id,
        backup_type="full",
        status="completed",
        cos_bucket="dr-bucket",
        cos_key="backups/test.json",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
    db_session.add(backup)
    await db_session.flush()

    # cluster (non-Velero) as target
    with pytest.raises(ValueError, match="Velero is not installed"):
        await k8s_service.restore_from_velero(
            backup_id=backup.id,
            target_cluster_id=cluster.cluster_id,
            db=db_session,
        )


# -- list_k8s_applications ---------------------------------------------------


@pytest.mark.asyncio
async def test_list_k8s_applications_returns_apps(
    db_session: AsyncSession,
    velero_cluster: K8sCluster,
    k8s_service: K8sBackupService,
):
    await k8s_service.create_velero_schedule(
        cluster_id=velero_cluster.cluster_id,
        namespace="prod",
        schedule="0 */6 * * *",
        db=db_session,
    )
    await k8s_service.create_velero_schedule(
        cluster_id=velero_cluster.cluster_id,
        namespace="staging",
        schedule="0 */12 * * *",
        db=db_session,
    )

    apps = await k8s_service.list_k8s_applications(
        cluster_id=velero_cluster.cluster_id,
        db=db_session,
    )
    assert len(apps) == 2
    namespaces = {a.namespace for a in apps}
    assert "prod" in namespaces
    assert "staging" in namespaces


@pytest.mark.asyncio
async def test_list_k8s_applications_returns_empty_for_unknown_cluster(
    db_session: AsyncSession,
    k8s_service: K8sBackupService,
):
    apps = await k8s_service.list_k8s_applications(
        cluster_id="cls-nonexistent",
        db=db_session,
    )
    assert apps == []
