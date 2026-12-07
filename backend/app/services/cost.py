"""Cost estimation service — IBM Cloud pricing for DR infrastructure.

Phase 1: Static cost estimation based on tier and resource counts.
Phase 3: AI-powered cost optimization recommendations and trend prediction.
"""

import json
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.resource import Resource
from app.models.snapshot import Snapshot

logger = logging.getLogger(__name__)

# IBM Cloud approximate pricing (USD/month)
# These are estimates; real pricing varies by region and commitment
PRICING = {
    "snapshot_storage_per_gb": 0.10,  # per GB/month for snapshot storage
    "cross_region_transfer_per_gb": 0.02,  # per GB for cross-region data transfer
    "vsi_standby_per_vcpu": 25.0,  # per vCPU/month for stopped standby VSIs
    "vsi_running_per_vcpu": 50.0,  # per vCPU/month for running standby VSIs
    "volume_per_gb": 0.10,  # per GB/month for block storage
    "file_storage_per_gb": 0.12,  # per GB/month for file storage
}

# Multipliers by tier for infra cost
TIER_INFRA = {
    "essential": {
        "has_standby": False,
        "snapshots_per_month": 30,  # daily
    },
    "business": {
        "has_standby": False,
        "snapshots_per_month": 180,  # every 4h
    },
    "critical": {
        "has_standby": True,
        "standby_running": False,  # stopped VSIs
        "snapshots_per_month": 720,  # every hour
    },
    "always_on": {
        "has_standby": True,
        "standby_running": True,  # running VSIs
        "snapshots_per_month": 2880,  # every 15 min
    },
}


class CostEstimator:
    """Estimates DR infrastructure costs per application and tier."""

    async def estimate(self, application_id: UUID, db: AsyncSession) -> dict:
        """Estimate monthly DR cost for an application."""
        result = await db.execute(select(Application).where(Application.id == application_id))
        app = result.scalar_one_or_none()
        if not app:
            return {"error": "Application not found", "total_monthly": 0}

        tier_config = TIER_INFRA.get(app.tier, TIER_INFRA["essential"])

        # Get resources
        res_result = await db.execute(
            select(Resource).where(Resource.application_id == application_id)
        )
        resources = res_result.scalars().all()

        # Get total snapshot storage
        resource_ids = [r.id for r in resources]
        id_filter = (
            Snapshot.resource_id.in_(resource_ids) if resource_ids else Snapshot.id.is_(None)
        )
        snap_size_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                id_filter,
                Snapshot.status == "available",
            )
        )
        total_snapshot_gb = snap_size_result.scalar_one() or 0

        # Estimate volume storage
        total_volume_gb = 0
        total_vcpus = 0
        for r in resources:
            import json

            raw = json.loads(r.raw_data) if r.raw_data != "{}" else {}
            if r.resource_type == "volume":
                total_volume_gb += raw.get("capacity", 100)
            elif r.resource_type == "vsi":
                vcpu = raw.get("vcpu", {}).get("count", 2)
                total_vcpus += vcpu

        # Calculate costs
        breakdown = {}

        # Snapshot storage cost
        snapshot_storage_cost = total_snapshot_gb * PRICING["snapshot_storage_per_gb"]
        breakdown["snapshot_storage"] = {
            "description": f"Snapshot storage ({total_snapshot_gb} GB)",
            "monthly": round(snapshot_storage_cost, 2),
        }

        # Cross-region transfer cost (estimated as snapshot size * snapshots/month)
        avg_snapshot_gb = total_snapshot_gb / max(len(resource_ids), 1)
        transfer_gb = avg_snapshot_gb * tier_config["snapshots_per_month"]
        transfer_cost = transfer_gb * PRICING["cross_region_transfer_per_gb"]
        breakdown["cross_region_transfer"] = {
            "description": f"Cross-region transfer (~{transfer_gb:.0f} GB/month)",
            "monthly": round(transfer_cost, 2),
        }

        # Standby infrastructure
        standby_cost = 0.0
        if tier_config.get("has_standby"):
            if tier_config.get("standby_running"):
                standby_cost = total_vcpus * PRICING["vsi_running_per_vcpu"]
                desc = f"Running standby VSIs ({total_vcpus} vCPUs)"
            else:
                standby_cost = total_vcpus * PRICING["vsi_standby_per_vcpu"]
                desc = f"Stopped standby VSIs ({total_vcpus} vCPUs)"
            breakdown["standby_infrastructure"] = {
                "description": desc,
                "monthly": round(standby_cost, 2),
            }

            # Standby volumes
            vol_cost = total_volume_gb * PRICING["volume_per_gb"]
            breakdown["standby_volumes"] = {
                "description": f"Standby block storage ({total_volume_gb} GB)",
                "monthly": round(vol_cost, 2),
            }
            standby_cost += vol_cost

        total = snapshot_storage_cost + transfer_cost + standby_cost

        return {
            "application_id": str(application_id),
            "application_name": app.name,
            "tier": app.tier,
            "breakdown": breakdown,
            "total_monthly": round(total, 2),
            "currency": "USD",
        }

    async def estimate_tier_comparison(self, application_id: UUID, db: AsyncSession) -> list[dict]:
        """Estimate cost for all tiers so user can compare."""
        result = await db.execute(select(Application).where(Application.id == application_id))
        app = result.scalar_one_or_none()
        if not app:
            return []

        original_tier = app.tier
        comparisons = []
        for tier in ["essential", "business", "critical", "always_on"]:
            app.tier = tier
            estimate = await self.estimate(application_id, db)
            comparisons.append(
                {
                    "tier": tier,
                    "total_monthly": estimate["total_monthly"],
                    "is_current": tier == original_tier,
                }
            )
        # Restore original tier
        app.tier = original_tier
        return comparisons

    # ------------------------------------------------------------------
    # Phase 3: AI-Powered Cost Optimization
    # ------------------------------------------------------------------

    def _get_watsonx(self):
        """Lazy-load WatsonxProvider."""
        from app.providers.ibm_cloud.watsonx import WatsonxProvider

        return WatsonxProvider()

    async def get_ai_recommendations(self, db: AsyncSession) -> list[dict]:
        """Use watsonx to generate cost optimization recommendations.

        Builds a prompt with cost data across all applications and asks the
        LLM to identify optimization opportunities (tier downgrades,
        schedule adjustments, storage cleanup, etc.).
        """
        # Gather cost data for all applications
        apps_result = await db.execute(select(Application))
        apps = apps_result.scalars().all()

        if not apps:
            return []

        cost_summaries = []
        total_monthly = 0.0
        for app in apps:
            estimate = await self.estimate(app.id, db)
            total_monthly += estimate.get("total_monthly", 0.0)
            cost_summaries.append(
                {
                    "name": app.name,
                    "tier": app.tier,
                    "source_region": app.source_region,
                    "target_region": app.target_region,
                    "monthly_cost": estimate.get("total_monthly", 0.0),
                    "breakdown": estimate.get("breakdown", {}),
                }
            )

        cost_text = json.dumps(cost_summaries, indent=2)

        prompt = (
            f"You are an IBM Cloud cost optimization expert "
            f"for disaster recovery infrastructure.\n"
            f"Analyze the following DR cost data and provide "
            f"specific optimization recommendations.\n\n"
            f"Total Monthly DR Cost: ${total_monthly:.2f}\n\n"
            f"Application Cost Data:\n"
            f"{cost_text}\n\n"
            f"For each recommendation provide:\n"
            f'- "id": unique string identifier (e.g., "rec-1")\n'
            f'- "title": short title (max 60 chars)\n'
            f'- "description": detailed explanation\n'
            f'- "estimated_savings_monthly": monthly savings in USD\n'
            f'- "category": one of [tier_optimization, '
            f"schedule_optimization, storage_cleanup, "
            f"region_optimization, resource_rightsizing]\n"
            f'- "priority": one of [high, medium, low]\n'
            f'- "action_label": button label for the action '
            f'(e.g., "Review Tier", "Adjust Schedule")\n\n'
            f"Generate 3-5 practical recommendations. "
            f"Respond with ONLY a valid JSON array, no other text."
        )

        try:
            watsonx = self._get_watsonx()
            raw = await watsonx.generate_text(prompt)
            text = raw.strip()

            recommendations = []
            try:
                recommendations = json.loads(text)
            except json.JSONDecodeError:
                start = text.find("[")
                end = text.rfind("]")
                if start != -1 and end != -1:
                    try:
                        recommendations = json.loads(text[start : end + 1])
                    except json.JSONDecodeError:
                        pass

            if isinstance(recommendations, list) and recommendations:
                return recommendations
        except Exception:
            logger.exception("watsonx cost recommendations failed, using fallback")

        # Fallback: rule-based recommendations
        return self._generate_fallback_recommendations(cost_summaries, total_monthly)

    def _generate_fallback_recommendations(
        self, cost_summaries: list[dict], total_monthly: float
    ) -> list[dict]:
        """Generate rule-based cost recommendations as a fallback."""
        recommendations = []
        rec_id = 0

        for summary in cost_summaries:
            tier = summary.get("tier", "essential")
            monthly = summary.get("monthly_cost", 0.0)
            name = summary.get("name", "Unknown")

            # Suggest tier downgrade if cost is high for always_on/critical
            if tier == "always_on" and monthly > 500:
                rec_id += 1
                recommendations.append(
                    {
                        "id": f"rec-{rec_id}",
                        "title": f"Review Always On tier for {name}",
                        "description": (
                            f"'{name}' is on the Always On tier at ${monthly:.2f}/mo. "
                            f"If near-zero RPO is not strictly required, downgrading to "
                            f"Critical tier could reduce costs significantly while maintaining "
                            f"15-30 minute RTO."
                        ),
                        "estimated_savings_monthly": round(monthly * 0.4, 2),
                        "category": "tier_optimization",
                        "priority": "high",
                        "action_label": "Review Tier",
                    }
                )

            if tier == "critical" and monthly > 300:
                rec_id += 1
                recommendations.append(
                    {
                        "id": f"rec-{rec_id}",
                        "title": f"Evaluate Business tier for {name}",
                        "description": (
                            f"'{name}' uses the Critical tier at ${monthly:.2f}/mo with "
                            f"pre-provisioned standby infrastructure. If 1-2 hour RTO is "
                            f"acceptable, the Business tier eliminates standby costs."
                        ),
                        "estimated_savings_monthly": round(monthly * 0.3, 2),
                        "category": "tier_optimization",
                        "priority": "medium",
                        "action_label": "Compare Tiers",
                    }
                )

            # Suggest snapshot schedule optimization
            breakdown = summary.get("breakdown", {})
            transfer = breakdown.get("cross_region_transfer", {})
            transfer_cost = transfer.get("monthly", 0)
            if transfer_cost > 100:
                rec_id += 1
                recommendations.append(
                    {
                        "id": f"rec-{rec_id}",
                        "title": f"Optimize cross-region transfer for {name}",
                        "description": (
                            f"Cross-region snapshot transfer for '{name}' costs "
                            f"${transfer_cost:.2f}/mo. Consider incremental snapshots "
                            f"or adjusting the replication schedule during low-change periods."
                        ),
                        "estimated_savings_monthly": round(transfer_cost * 0.25, 2),
                        "category": "schedule_optimization",
                        "priority": "medium",
                        "action_label": "Adjust Schedule",
                    }
                )

        # General recommendation if no specific ones were generated
        if not recommendations:
            recommendations.append(
                {
                    "id": "rec-1",
                    "title": "Review snapshot retention policies",
                    "description": (
                        "Ensure expired snapshots are being cleaned up. Reducing "
                        "snapshot retention from 30 days to 14 days where compliance "
                        "allows can reduce storage costs."
                    ),
                    "estimated_savings_monthly": round(total_monthly * 0.1, 2),
                    "category": "storage_cleanup",
                    "priority": "low",
                    "action_label": "Review Retention",
                }
            )

        return recommendations

    async def analyze_usage_patterns(self, db: AsyncSession) -> dict:
        """Detect usage patterns that suggest scheduling optimization opportunities.

        Analyzes snapshot creation timestamps to identify low-activity periods
        (weekends, off-hours) where snapshot frequency could be reduced.
        """
        # Get snapshot timestamps from the last 30 days
        cutoff = datetime.now(UTC) - timedelta(days=30)

        result = await db.execute(
            select(Snapshot.captured_at).where(
                Snapshot.captured_at >= cutoff,
                Snapshot.captured_at.is_not(None),
                Snapshot.status.in_(["available", "completed"]),
            )
        )
        timestamps = [row[0] for row in result.all() if row[0] is not None]

        if not timestamps:
            return {
                "patterns_detected": False,
                "message": "Not enough snapshot data to detect patterns.",
                "suggestions": [],
            }

        # Analyze by hour of day and day of week
        hour_counts: dict[int, int] = {}
        weekday_counts: dict[int, int] = {}

        for ts in timestamps:
            hour = ts.hour
            weekday = ts.weekday()  # 0=Monday, 6=Sunday
            hour_counts[hour] = hour_counts.get(hour, 0) + 1
            weekday_counts[weekday] = weekday_counts.get(weekday, 0) + 1

        total = len(timestamps)
        suggestions = []

        # Check for weekend reduction opportunity
        weekend_count = weekday_counts.get(5, 0) + weekday_counts.get(6, 0)
        weekday_count = total - weekend_count
        if weekday_count > 0 and total > 10:
            weekend_pct = weekend_count / total * 100

            # If weekend activity is much lower than weekday
            avg_weekday = weekday_count / 5
            avg_weekend = weekend_count / 2 if weekend_count else 0
            if avg_weekday > 0 and avg_weekend / avg_weekday < 0.5:
                suggestions.append(
                    {
                        "type": "weekend_reduction",
                        "title": "Reduce weekend snapshot frequency",
                        "description": (
                            f"Weekend snapshot volume is {weekend_pct:.0f}% of total, "
                            f"suggesting lower change rates. Consider reducing snapshot "
                            f"frequency on weekends to save on storage and transfer costs."
                        ),
                        "weekend_avg": round(avg_weekend, 1),
                        "weekday_avg": round(avg_weekday, 1),
                    }
                )

        # Check for off-hours reduction opportunity
        business_hours = sum(hour_counts.get(h, 0) for h in range(8, 18))
        off_hours = total - business_hours
        if total > 20:
            avg_business = business_hours / 10
            avg_off = off_hours / 14 if off_hours else 0
            if avg_business > 0 and avg_off / avg_business < 0.3:
                suggestions.append(
                    {
                        "type": "off_hours_reduction",
                        "title": "Reduce off-hours snapshot frequency",
                        "description": (
                            "Off-hours (6pm-8am) show significantly lower data change rates. "
                            "Reducing snapshot frequency during these hours could save on "
                            "storage and transfer costs without impacting RPO targets."
                        ),
                        "business_hours_avg": round(avg_business, 1),
                        "off_hours_avg": round(avg_off, 1),
                    }
                )

        return {
            "patterns_detected": len(suggestions) > 0,
            "total_snapshots_analyzed": total,
            "analysis_period_days": 30,
            "hour_distribution": dict(sorted(hour_counts.items())),
            "weekday_distribution": dict(sorted(weekday_counts.items())),
            "suggestions": suggestions,
        }

    async def predict_cost_growth(self, db: AsyncSession, months: int = 6) -> dict:
        """Simple trend extrapolation of monthly costs.

        Uses the current cost and resource growth rate to predict future costs.
        """
        # Get current total cost
        apps_result = await db.execute(select(Application))
        apps = apps_result.scalars().all()

        current_total = 0.0
        app_costs = []
        for app in apps:
            estimate = await self.estimate(app.id, db)
            cost = estimate.get("total_monthly", 0.0)
            current_total += cost
            app_costs.append(
                {
                    "name": app.name,
                    "tier": app.tier,
                    "current_monthly": cost,
                }
            )

        # Estimate growth rate from snapshot storage trend
        now = datetime.now(UTC)
        recent_30d = now - timedelta(days=30)
        prior_30d = recent_30d - timedelta(days=30)

        recent_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.captured_at >= recent_30d,
                Snapshot.status.in_(["available", "completed"]),
            )
        )
        recent_gb = float(recent_result.scalar_one() or 0)

        prior_result = await db.execute(
            select(func.coalesce(func.sum(Snapshot.size_gb), 0)).where(
                Snapshot.captured_at >= prior_30d,
                Snapshot.captured_at < recent_30d,
                Snapshot.status.in_(["available", "completed"]),
            )
        )
        prior_gb = float(prior_result.scalar_one() or 0)

        # Calculate monthly growth rate
        if prior_gb > 0:
            growth_rate = (recent_gb - prior_gb) / prior_gb
        else:
            growth_rate = 0.05  # Default 5% monthly growth if no prior data

        # Cap growth rate to reasonable bounds
        growth_rate = max(-0.1, min(0.3, growth_rate))

        # Project costs
        projections = []
        for month_offset in range(1, months + 1):
            projected_date = now + timedelta(days=30 * month_offset)
            projected_cost = current_total * ((1 + growth_rate) ** month_offset)
            projections.append(
                {
                    "month": projected_date.strftime("%Y-%m"),
                    "projected_monthly": round(projected_cost, 2),
                }
            )

        return {
            "current_monthly": round(current_total, 2),
            "growth_rate_monthly": round(growth_rate * 100, 1),
            "recent_storage_gb": round(recent_gb, 1),
            "prior_storage_gb": round(prior_gb, 1),
            "projections": projections,
            "currency": "USD",
        }
