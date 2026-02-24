"""MSP dashboard service — aggregate views across child tenants."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.account import Account
from app.models.application import Application
from app.models.recovery import RecoveryEvent
from app.models.resource import Resource
from app.models.tenant import Tenant


class MSPDashboardService:
    """Provides aggregated metrics and comparisons for MSP parent tenants."""

    async def get_msp_overview(
        self,
        parent_tenant_id: str,
        db: AsyncSession,
    ) -> dict:
        """Get aggregated statistics across all child tenants of an MSP parent.

        Returns overall counts and a breakdown by child tenant.
        """
        # Get all child tenant IDs
        result = await db.execute(
            select(Tenant).where(
                Tenant.parent_id == parent_tenant_id,
                Tenant.status != "deleted",
            )
        )
        children = list(result.scalars().all())
        child_ids = [str(t.id) for t in children]

        if not child_ids:
            return {
                "parent_tenant_id": parent_tenant_id,
                "total_child_tenants": 0,
                "total_applications": 0,
                "total_accounts": 0,
                "total_resources": 0,
                "total_recovery_events": 0,
                "children": [],
            }

        # Aggregate counts across all children
        total_apps = await db.execute(
            select(func.count(Application.id)).where(
                Application.tenant_id.in_(child_ids)
            )
        )
        total_accounts = await db.execute(
            select(func.count(Account.id)).where(
                Account.tenant_id.in_(child_ids)
            )
        )
        total_resources = await db.execute(
            select(func.count(Resource.id)).where(
                Resource.tenant_id.in_(child_ids)
            )
        )
        total_recoveries = await db.execute(
            select(func.count(RecoveryEvent.id)).where(
                RecoveryEvent.tenant_id.in_(child_ids)
            )
        )

        # Per-child summary
        children_summary = []
        for child in children:
            cid = str(child.id)
            app_count = await db.execute(
                select(func.count(Application.id)).where(
                    Application.tenant_id == cid
                )
            )
            acc_count = await db.execute(
                select(func.count(Account.id)).where(
                    Account.tenant_id == cid
                )
            )
            res_count = await db.execute(
                select(func.count(Resource.id)).where(
                    Resource.tenant_id == cid
                )
            )
            children_summary.append({
                "tenant_id": cid,
                "tenant_name": child.name,
                "tenant_slug": child.slug,
                "status": child.status,
                "applications": app_count.scalar_one(),
                "accounts": acc_count.scalar_one(),
                "resources": res_count.scalar_one(),
            })

        return {
            "parent_tenant_id": parent_tenant_id,
            "total_child_tenants": len(children),
            "total_applications": total_apps.scalar_one(),
            "total_accounts": total_accounts.scalar_one(),
            "total_resources": total_resources.scalar_one(),
            "total_recovery_events": total_recoveries.scalar_one(),
            "children": children_summary,
        }

    async def get_tenant_comparison(
        self,
        parent_tenant_id: str,
        db: AsyncSession,
    ) -> list[dict]:
        """Compare key metrics across child tenants of an MSP parent.

        Returns a list of per-tenant metric dictionaries including:
        - Application count and tier distribution
        - Average confidence score
        - Resource count
        - Recovery event count and success rate
        """
        result = await db.execute(
            select(Tenant).where(
                Tenant.parent_id == parent_tenant_id,
                Tenant.status != "deleted",
            ).order_by(Tenant.name)
        )
        children = list(result.scalars().all())

        comparisons = []
        for child in children:
            cid = str(child.id)

            # Application counts by tier
            tier_result = await db.execute(
                select(Application.tier, func.count(Application.id))
                .where(Application.tenant_id == cid)
                .group_by(Application.tier)
            )
            tier_breakdown = {row[0]: row[1] for row in tier_result.all()}

            # Average confidence
            avg_confidence = await db.execute(
                select(func.avg(Application.confidence_score)).where(
                    Application.tenant_id == cid
                )
            )
            avg_conf_val = avg_confidence.scalar_one()

            # Resource count
            res_count = await db.execute(
                select(func.count(Resource.id)).where(
                    Resource.tenant_id == cid
                )
            )

            # Recovery events
            recovery_total = await db.execute(
                select(func.count(RecoveryEvent.id)).where(
                    RecoveryEvent.tenant_id == cid
                )
            )
            recovery_success = await db.execute(
                select(func.count(RecoveryEvent.id)).where(
                    RecoveryEvent.tenant_id == cid,
                    RecoveryEvent.status == "completed",
                )
            )
            total_rec = recovery_total.scalar_one()
            success_rec = recovery_success.scalar_one()

            comparisons.append({
                "tenant_id": cid,
                "tenant_name": child.name,
                "tenant_slug": child.slug,
                "applications_total": sum(tier_breakdown.values()),
                "tier_breakdown": tier_breakdown,
                "avg_confidence_score": round(avg_conf_val, 1) if avg_conf_val else 0,
                "resources": res_count.scalar_one(),
                "recovery_events_total": total_rec,
                "recovery_success_rate": (
                    round(success_rec / total_rec * 100, 1) if total_rec > 0 else 0
                ),
            })

        return comparisons
