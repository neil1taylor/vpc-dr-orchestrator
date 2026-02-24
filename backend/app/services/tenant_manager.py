"""Tenant manager service — CRUD and quota management for multi-tenant architecture."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.resource import Resource
from app.models.tenant import Tenant


class TenantManagerService:
    """Manages tenant lifecycle, quotas, and hierarchy for MSP multi-tenancy."""

    async def create_tenant(
        self,
        name: str,
        slug: str,
        tenant_type: str,
        parent_id: uuid.UUID | None,
        db: AsyncSession,
    ) -> Tenant:
        """Create a new tenant.

        Parameters
        ----------
        name:
            Display name for the tenant.
        slug:
            URL-safe unique identifier.
        tenant_type:
            One of 'direct', 'msp_parent', 'msp_child'.
        parent_id:
            Parent tenant UUID (required for msp_child, null otherwise).
        db:
            Async database session.

        Returns
        -------
        Tenant
            The newly created tenant record.

        Raises
        ------
        ValueError
            If an msp_child is created without a valid parent, or if the
            slug is already taken.
        """
        # Validate parent exists for msp_child
        if tenant_type == "msp_child":
            if not parent_id:
                raise ValueError("MSP child tenants require a parent_id")
            result = await db.execute(
                select(Tenant).where(Tenant.id == parent_id)
            )
            parent = result.scalar_one_or_none()
            if not parent:
                raise ValueError(f"Parent tenant {parent_id} not found")
            if parent.tenant_type != "msp_parent":
                raise ValueError("Parent must be an msp_parent tenant")

        # Check slug uniqueness
        result = await db.execute(
            select(Tenant).where(Tenant.slug == slug)
        )
        if result.scalar_one_or_none():
            raise ValueError(f"Tenant slug '{slug}' is already taken")

        tenant = Tenant(
            name=name,
            slug=slug,
            tenant_type=tenant_type,
            parent_id=parent_id,
            status="active",
        )
        db.add(tenant)
        await db.commit()
        await db.refresh(tenant)
        return tenant

    async def get_tenant(
        self,
        tenant_id: uuid.UUID,
        db: AsyncSession,
    ) -> Tenant | None:
        """Get a tenant by ID.

        Returns None if the tenant does not exist.
        """
        result = await db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        return result.scalar_one_or_none()

    async def list_tenants(
        self,
        parent_id: uuid.UUID | None,
        db: AsyncSession,
    ) -> list[Tenant]:
        """List tenants.

        If parent_id is provided, lists only child tenants of that parent.
        Otherwise lists all top-level tenants (direct and msp_parent).
        """
        if parent_id:
            result = await db.execute(
                select(Tenant)
                .where(Tenant.parent_id == parent_id)
                .order_by(Tenant.created_at.desc())
            )
        else:
            result = await db.execute(
                select(Tenant)
                .where(Tenant.parent_id.is_(None))
                .order_by(Tenant.created_at.desc())
            )
        return list(result.scalars().all())

    async def update_tenant(
        self,
        tenant_id: uuid.UUID,
        updates: dict,
        db: AsyncSession,
    ) -> Tenant | None:
        """Update tenant properties.

        Supports updating: name, settings_json, max_applications, max_accounts.

        Returns the updated tenant, or None if not found.
        """
        result = await db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            return None

        allowed_fields = {
            "name",
            "settings_json",
            "max_applications",
            "max_accounts",
        }
        for key, value in updates.items():
            if key in allowed_fields:
                setattr(tenant, key, value)

        await db.commit()
        await db.refresh(tenant)
        return tenant

    async def suspend_tenant(
        self,
        tenant_id: uuid.UUID,
        db: AsyncSession,
    ) -> Tenant | None:
        """Suspend a tenant, preventing API access.

        Returns the updated tenant, or None if not found.
        """
        result = await db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            return None

        tenant.status = "suspended"
        await db.commit()
        await db.refresh(tenant)
        return tenant

    async def get_tenant_stats(
        self,
        tenant_id: uuid.UUID,
        db: AsyncSession,
    ) -> dict:
        """Get resource counts for a tenant.

        Returns a dict with counts of applications, accounts, and resources
        belonging to this tenant.
        """
        app_count = await db.execute(
            select(func.count(Application.id)).where(
                Application.tenant_id == str(tenant_id)
            )
        )
        account_count = await db.execute(
            select(func.count(Account.id)).where(
                Account.tenant_id == str(tenant_id)
            )
        )
        resource_count = await db.execute(
            select(func.count(Resource.id)).where(
                Resource.tenant_id == str(tenant_id)
            )
        )

        return {
            "tenant_id": str(tenant_id),
            "applications": app_count.scalar_one(),
            "accounts": account_count.scalar_one(),
            "resources": resource_count.scalar_one(),
        }

    async def check_quota(
        self,
        tenant_id: uuid.UUID,
        resource_type: str,
        db: AsyncSession,
    ) -> dict:
        """Check if a tenant can create more of a given resource type.

        Parameters
        ----------
        tenant_id:
            The tenant to check.
        resource_type:
            One of 'applications' or 'accounts'.
        db:
            Async database session.

        Returns
        -------
        dict
            Contains 'allowed' (bool), 'current' (int), 'limit' (int or None).
        """
        result = await db.execute(
            select(Tenant).where(Tenant.id == tenant_id)
        )
        tenant = result.scalar_one_or_none()
        if not tenant:
            return {"allowed": False, "current": 0, "limit": 0, "reason": "Tenant not found"}

        if resource_type == "applications":
            count_result = await db.execute(
                select(func.count(Application.id)).where(
                    Application.tenant_id == str(tenant_id)
                )
            )
            current = count_result.scalar_one()
            limit = tenant.max_applications
        elif resource_type == "accounts":
            count_result = await db.execute(
                select(func.count(Account.id)).where(
                    Account.tenant_id == str(tenant_id)
                )
            )
            current = count_result.scalar_one()
            limit = tenant.max_accounts
        else:
            return {
                "allowed": False,
                "current": 0,
                "limit": 0,
                "reason": f"Unknown resource type: {resource_type}",
            }

        if limit is None:
            # No quota set — unlimited
            return {"allowed": True, "current": current, "limit": None}

        allowed = current < limit
        result_dict = {"allowed": allowed, "current": current, "limit": limit}
        if not allowed:
            result_dict["reason"] = (
                f"Quota exceeded: {current}/{limit} {resource_type}"
            )
        return result_dict
