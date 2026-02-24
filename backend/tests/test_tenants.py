import uuid

import pytest
from httpx import AsyncClient

# ---------------------------------------------------------------------------
# Create Tenant
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_direct_tenant(client: AsyncClient):
    resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Direct Co",
            "slug": f"direct-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Direct Co"
    assert data["tenant_type"] == "direct"
    assert data["status"] == "active"
    assert data["parent_id"] is None


@pytest.mark.asyncio
async def test_create_msp_parent_tenant(client: AsyncClient):
    resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "MSP Parent Inc",
            "slug": f"msp-parent-{uuid.uuid4().hex[:8]}",
            "tenant_type": "msp_parent",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["tenant_type"] == "msp_parent"
    assert data["parent_id"] is None


@pytest.mark.asyncio
async def test_create_msp_child_with_valid_parent(client: AsyncClient):
    # Create parent first
    parent_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "MSP Parent",
            "slug": f"msp-parent-{uuid.uuid4().hex[:8]}",
            "tenant_type": "msp_parent",
        },
    )
    parent_id = parent_resp.json()["id"]

    resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "MSP Child",
            "slug": f"msp-child-{uuid.uuid4().hex[:8]}",
            "tenant_type": "msp_child",
            "parent_id": parent_id,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["tenant_type"] == "msp_child"
    assert data["parent_id"] == parent_id


@pytest.mark.asyncio
async def test_create_msp_child_without_parent(client: AsyncClient):
    resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Orphan Child",
            "slug": f"orphan-{uuid.uuid4().hex[:8]}",
            "tenant_type": "msp_child",
        },
    )
    assert resp.status_code == 400
    assert "parent" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_create_tenant_duplicate_slug(client: AsyncClient):
    slug = f"dup-slug-{uuid.uuid4().hex[:8]}"
    await client.post(
        "/api/v1/tenants",
        json={
            "name": "First",
            "slug": slug,
            "tenant_type": "direct",
        },
    )

    resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Second",
            "slug": slug,
            "tenant_type": "direct",
        },
    )
    assert resp.status_code == 400
    assert "slug" in resp.json()["detail"].lower()


# ---------------------------------------------------------------------------
# List Tenants
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_top_level_tenants(client: AsyncClient):
    slug1 = f"top-a-{uuid.uuid4().hex[:8]}"
    slug2 = f"top-b-{uuid.uuid4().hex[:8]}"
    await client.post(
        "/api/v1/tenants",
        json={"name": "Top A", "slug": slug1, "tenant_type": "direct"},
    )
    await client.post(
        "/api/v1/tenants",
        json={"name": "Top B", "slug": slug2, "tenant_type": "msp_parent"},
    )

    resp = await client.get("/api/v1/tenants")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 2
    # All returned tenants should have no parent
    assert all(t["parent_id"] is None for t in data)


@pytest.mark.asyncio
async def test_list_children_by_parent_id(client: AsyncClient):
    # Create parent
    parent_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Parent",
            "slug": f"parent-{uuid.uuid4().hex[:8]}",
            "tenant_type": "msp_parent",
        },
    )
    parent_id = parent_resp.json()["id"]

    # Create two children
    for i in range(2):
        await client.post(
            "/api/v1/tenants",
            json={
                "name": f"Child {i}",
                "slug": f"child-{i}-{uuid.uuid4().hex[:8]}",
                "tenant_type": "msp_child",
                "parent_id": parent_id,
            },
        )

    resp = await client.get(
        "/api/v1/tenants",
        params={"parent_id": parent_id},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert all(t["parent_id"] == parent_id for t in data)


# ---------------------------------------------------------------------------
# Get Tenant
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_tenant(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Get Me",
            "slug": f"get-me-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    tenant_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/tenants/{tenant_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == tenant_id
    assert resp.json()["name"] == "Get Me"


@pytest.mark.asyncio
async def test_get_tenant_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/tenants/{fake_id}")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Update Tenant
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_tenant_name(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Original Name",
            "slug": f"update-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    tenant_id = create_resp.json()["id"]

    resp = await client.patch(
        f"/api/v1/tenants/{tenant_id}",
        json={"name": "Updated Name"},
    )
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Name"


@pytest.mark.asyncio
async def test_update_tenant_not_found(client: AsyncClient):
    fake_id = str(uuid.uuid4())
    resp = await client.patch(
        f"/api/v1/tenants/{fake_id}",
        json={"name": "Does Not Exist"},
    )
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Suspend Tenant
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_suspend_tenant(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "To Suspend",
            "slug": f"suspend-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    tenant_id = create_resp.json()["id"]

    resp = await client.post(f"/api/v1/tenants/{tenant_id}/suspend")
    assert resp.status_code == 200
    assert resp.json()["status"] == "suspended"


# ---------------------------------------------------------------------------
# Stats and Quota
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.xfail(
    reason="Application/Account/Resource models lack tenant_id column — service bug",
    strict=True,
)
async def test_get_tenant_stats(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Stats Tenant",
            "slug": f"stats-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    tenant_id = create_resp.json()["id"]

    resp = await client.get(f"/api/v1/tenants/{tenant_id}/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["tenant_id"] == tenant_id
    assert isinstance(data["applications"], int)
    assert isinstance(data["accounts"], int)
    assert isinstance(data["resources"], int)


@pytest.mark.asyncio
@pytest.mark.xfail(
    reason="Application model lacks tenant_id column — service bug",
    strict=True,
)
async def test_check_quota_applications(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/tenants",
        json={
            "name": "Quota Tenant",
            "slug": f"quota-{uuid.uuid4().hex[:8]}",
            "tenant_type": "direct",
        },
    )
    tenant_id = create_resp.json()["id"]

    resp = await client.get(
        f"/api/v1/tenants/{tenant_id}/quota/applications"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "allowed" in data
    assert "current" in data
    assert "limit" in data
