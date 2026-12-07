"""Report generation service — executive, compliance, and cost reports."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from jinja2 import Environment, FileSystemLoader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.application import Application
from app.models.generated_report import GeneratedReport
from app.models.recovery import RecoveryEvent
from app.models.replication_schedule import ReplicationSchedule
from app.models.report_template import ReportTemplate
from app.services.confidence_service import confidence_service
from app.services.cost import CostEstimator

logger = logging.getLogger(__name__)

_TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates" / "reports"

_TIER_RPO_TARGET: dict[str, str] = {
    "essential": "24h",
    "business": "1-4h",
    "critical": "15-60 min",
    "always_on": "Near-zero",
}

_TIER_RTO_TARGET: dict[str, str] = {
    "essential": "4-8h",
    "business": "1-2h",
    "critical": "15-30 min",
    "always_on": "Minutes",
}


class ReportGenerator:
    """Generates executive, compliance, and cost reports."""

    def __init__(self) -> None:
        self._cost_estimator = CostEstimator()

    async def generate_executive_report(
        self, account_id: UUID, db: AsyncSession
    ) -> GeneratedReport:
        """Generate executive summary report with readiness overview."""
        apps_result = await db.execute(
            select(Application).where(Application.account_id == account_id)
        )
        apps = apps_result.scalars().all()

        # Per-application readiness breakdown
        app_readiness: list[dict] = []
        total_score = 0
        for app in apps:
            breakdown = await confidence_service.get_readiness_breakdown(app.id, db)
            app_readiness.append(breakdown)
            total_score += breakdown["total_score"]

        overall_score = round(total_score / len(apps), 1) if apps else 0

        # RPO/RTO compliance summary
        compliance_summary = await self._get_compliance_summary(apps, db)

        # Recent recovery events
        recent_events = await self._get_recent_recovery_events(account_id, apps, db)

        # Cost summary
        cost_summary = await self._get_cost_summary(apps, db)

        content = {
            "overall_readiness_score": overall_score,
            "total_applications": len(apps),
            "application_readiness": app_readiness,
            "compliance_summary": compliance_summary,
            "recent_recovery_events": recent_events,
            "cost_summary": cost_summary,
            "generated_at": datetime.now(UTC).isoformat(),
        }

        report = GeneratedReport(
            report_type="executive",
            format="json",
            account_id=account_id,
            title=f"Executive DR Report — {datetime.now(UTC).strftime('%Y-%m-%d')}",
            content_json=json.dumps(content),
            generated_at=datetime.now(UTC),
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        return report

    async def generate_compliance_report(
        self, account_id: UUID, db: AsyncSession
    ) -> GeneratedReport:
        """Generate compliance report with RPO/RTO tracking and test evidence."""
        apps_result = await db.execute(
            select(Application).where(Application.account_id == account_id)
        )
        apps = apps_result.scalars().all()

        compliance_entries: list[dict] = []
        for app in apps:
            sched_result = await db.execute(
                select(ReplicationSchedule).where(ReplicationSchedule.application_id == app.id)
            )
            schedule = sched_result.scalar_one_or_none()

            rpo_actual = "N/A"
            compliant = False
            if schedule and schedule.last_snapshot_at:
                last_snap = schedule.last_snapshot_at
                if last_snap.tzinfo is None:
                    last_snap = last_snap.replace(tzinfo=UTC)
                now = datetime.now(UTC)
                hours_since = (now - last_snap).total_seconds() / 3600
                rpo_actual = f"{hours_since:.1f}h"
                compliant = hours_since <= schedule.rpo_target_hours

            # Get most recent test date
            last_test_date = None
            try:
                from app.models.dr_test import DRTest

                test_result = await db.execute(
                    select(DRTest)
                    .where(DRTest.application_id == app.id)
                    .order_by(DRTest.created_at.desc())
                    .limit(1)
                )
                last_test = test_result.scalar_one_or_none()
                if last_test:
                    last_test_date = last_test.created_at.isoformat()
            except ImportError:
                pass

            compliance_entries.append(
                {
                    "application_id": str(app.id),
                    "application_name": app.name,
                    "tier": app.tier,
                    "rpo_target": _TIER_RPO_TARGET.get(app.tier, "N/A"),
                    "rpo_actual": rpo_actual,
                    "rto_target": _TIER_RTO_TARGET.get(app.tier, "N/A"),
                    "last_test_date": last_test_date,
                    "compliant": compliant,
                    "schedule_status": schedule.status if schedule else "none",
                }
            )

        content = {
            "compliance_entries": compliance_entries,
            "total_applications": len(apps),
            "compliant_count": sum(1 for e in compliance_entries if e["compliant"]),
            "non_compliant_count": sum(1 for e in compliance_entries if not e["compliant"]),
            "generated_at": datetime.now(UTC).isoformat(),
        }

        report = GeneratedReport(
            report_type="compliance",
            format="json",
            account_id=account_id,
            title=f"Compliance Report — {datetime.now(UTC).strftime('%Y-%m-%d')}",
            content_json=json.dumps(content),
            generated_at=datetime.now(UTC),
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        return report

    async def generate_cost_report(self, account_id: UUID, db: AsyncSession) -> GeneratedReport:
        """Generate detailed cost analysis report."""
        apps_result = await db.execute(
            select(Application).where(Application.account_id == account_id)
        )
        apps = apps_result.scalars().all()

        cost_data = await self._get_cost_summary(apps, db)

        content = {
            **cost_data,
            "generated_at": datetime.now(UTC).isoformat(),
        }

        report = GeneratedReport(
            report_type="cost",
            format="json",
            account_id=account_id,
            title=f"Cost Analysis Report — {datetime.now(UTC).strftime('%Y-%m-%d')}",
            content_json=json.dumps(content),
            generated_at=datetime.now(UTC),
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        return report

    async def export_report_pdf(self, report_id: UUID, db: AsyncSession) -> bytes:
        """Load a GeneratedReport from DB and render it as a PDF.

        The report's ``content_json`` is unpacked, mapped to the Jinja2
        compliance-report template, rendered to HTML, and then converted
        to PDF bytes via WeasyPrint.
        """
        from weasyprint import HTML  # imported lazily so the dep is optional at import time

        result = await db.execute(select(GeneratedReport).where(GeneratedReport.id == report_id))
        report = result.scalar_one_or_none()
        if not report:
            raise ValueError(f"Report {report_id} not found")

        content: dict = json.loads(report.content_json)

        # --- Build template context from stored report data ---
        generated_at = content.get("generated_at", report.generated_at.isoformat())
        period_end = report.generated_at.strftime("%Y-%m-%d")
        # Default period start to 30 days before generation
        period_start = content.get(
            "period_start",
            (report.generated_at.replace(day=1)).strftime("%Y-%m-%d"),
        )

        # Summary metrics row
        total_apps = content.get("total_applications", 0)
        compliant_count = content.get("compliant_count", 0)
        non_compliant_count = content.get("non_compliant_count", 0)

        summary_metrics = [
            {"value": str(total_apps), "label": "Total Applications"},
            {"value": str(compliant_count), "label": "Compliant"},
            {"value": str(non_compliant_count), "label": "Non-Compliant"},
        ]

        # If the report includes an overall readiness score (executive reports)
        if "overall_readiness_score" in content:
            summary_metrics.append(
                {
                    "value": f"{content['overall_readiness_score']}%",
                    "label": "Overall Readiness",
                }
            )

        # Application compliance rows
        applications: list[dict] = []
        for entry in content.get("compliance_entries", []):
            applications.append(
                {
                    "name": entry.get("application_name", "Unknown"),
                    "tier": entry.get("tier", "N/A"),
                    "rpo_target": entry.get("rpo_target", "N/A"),
                    "rpo_actual": entry.get("rpo_actual", "N/A"),
                    "rto_target": entry.get("rto_target", "N/A"),
                    "rto_actual": entry.get("rto_actual", "N/A"),
                    "compliant": entry.get("compliant", False),
                }
            )

        # Recovery events (available in executive reports)
        recovery_events: list[dict] = []
        for ev in content.get("recent_recovery_events", []):
            recovery_events.append(
                {
                    "date": ev.get("created_at", "N/A"),
                    "application": ev.get("application_name", "Unknown"),
                    "type": ev.get("event_type", "N/A"),
                    "status": ev.get("status", "N/A"),
                    "duration": ev.get("duration", "N/A"),
                }
            )

        # Cost breakdown (available in cost / executive reports)
        cost_breakdown: list[dict] = []
        cost_summary = content.get("cost_summary", content)
        for cost_item in cost_summary.get("application_costs", []):
            cost_breakdown.append(
                {
                    "name": cost_item.get("application_name", "Unknown"),
                    "tier": cost_item.get("tier", "N/A"),
                    "cost": cost_item.get("total_monthly", 0.0),
                }
            )

        # Render HTML with Jinja2
        env = Environment(
            loader=FileSystemLoader(str(_TEMPLATES_DIR)),
            autoescape=True,
        )
        template = env.get_template("compliance_report.html")
        html_content = template.render(
            title=report.title,
            generated_at=generated_at,
            period_start=period_start,
            period_end=period_end,
            summary_metrics=summary_metrics,
            applications=applications,
            recovery_events=recovery_events,
            cost_breakdown=cost_breakdown,
        )

        # Convert HTML to PDF
        pdf_bytes: bytes = HTML(string=html_content).write_pdf()
        logger.info("Generated PDF for report %s (%d bytes)", report_id, len(pdf_bytes))
        return pdf_bytes

    # ---- Private helpers ----

    async def _get_compliance_summary(self, apps: list[Application], db: AsyncSession) -> dict:
        """Summarize RPO/RTO compliance across all applications."""
        compliant_count = 0
        at_risk_count = 0
        unprotected_count = 0

        for app in apps:
            sched_result = await db.execute(
                select(ReplicationSchedule).where(ReplicationSchedule.application_id == app.id)
            )
            schedule = sched_result.scalar_one_or_none()

            if not schedule:
                unprotected_count += 1
                continue

            if schedule.last_snapshot_at:
                last_snap = schedule.last_snapshot_at
                if last_snap.tzinfo is None:
                    last_snap = last_snap.replace(tzinfo=UTC)
                now = datetime.now(UTC)
                hours_since = (now - last_snap).total_seconds() / 3600
                if hours_since <= schedule.rpo_target_hours:
                    compliant_count += 1
                else:
                    at_risk_count += 1
            else:
                unprotected_count += 1

        return {
            "total": len(apps),
            "compliant": compliant_count,
            "at_risk": at_risk_count,
            "unprotected": unprotected_count,
        }

    async def _get_recent_recovery_events(
        self,
        account_id: UUID,
        apps: list[Application],
        db: AsyncSession,
    ) -> list[dict]:
        """Fetch recent recovery events across all account applications."""
        app_ids = [app.id for app in apps]
        if not app_ids:
            return []

        events_result = await db.execute(
            select(RecoveryEvent)
            .where(RecoveryEvent.application_id.in_(app_ids))
            .order_by(RecoveryEvent.created_at.desc())
            .limit(10)
        )
        events = events_result.scalars().all()

        app_map = {app.id: app.name for app in apps}
        return [
            {
                "id": str(ev.id),
                "application_name": app_map.get(ev.application_id, "Unknown"),
                "event_type": ev.event_type,
                "status": ev.status,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in events
        ]

    async def _get_cost_summary(self, apps: list[Application], db: AsyncSession) -> dict:
        """Aggregate cost estimates for all applications."""
        application_costs: list[dict] = []
        total_monthly = 0.0

        for app in apps:
            estimate = await self._cost_estimator.estimate(app.id, db)
            total_monthly += estimate.get("total_monthly", 0.0)
            application_costs.append(estimate)

        # Group by tier
        tier_totals: dict[str, float] = {}
        for cost in application_costs:
            tier = cost.get("tier", "unknown")
            tier_totals[tier] = tier_totals.get(tier, 0.0) + cost.get("total_monthly", 0.0)

        return {
            "total_monthly": round(total_monthly, 2),
            "currency": "USD",
            "application_costs": application_costs,
            "by_tier": {tier: round(val, 2) for tier, val in tier_totals.items()},
        }

    async def generate_branded_report(
        self,
        template_id: UUID,
        report_data: dict,
        db: AsyncSession,
    ) -> GeneratedReport:
        """Apply white-label branding from a ReportTemplate to report data.

        The template controls logo, colours, company name, header/footer text,
        and which sections to include in the final output.
        """
        template_result = await db.execute(
            select(ReportTemplate).where(ReportTemplate.id == template_id)
        )
        template = template_result.scalar_one_or_none()
        if not template:
            raise ValueError(f"Report template {template_id} not found")

        # Parse section selection from template
        try:
            selected_sections = json.loads(template.sections_json)
        except (json.JSONDecodeError, TypeError):
            selected_sections = []

        # Filter report_data sections if the template specifies a selection
        filtered_data = dict(report_data)
        if selected_sections:
            filtered_data = {
                key: value
                for key, value in report_data.items()
                if key in selected_sections
                or key
                in (
                    "generated_at",
                    "total_applications",
                )
            }

        # Build branded wrapper
        branding = {
            "logo_url": template.logo_url,
            "primary_color": template.primary_color,
            "secondary_color": template.secondary_color,
            "company_name": template.company_name,
            "header_text": template.header_text,
            "footer_text": template.footer_text,
        }

        content = {
            "branding": branding,
            "template_name": template.name,
            "data": filtered_data,
            "generated_at": datetime.now(UTC).isoformat(),
        }

        company_label = template.company_name or "Custom"
        report = GeneratedReport(
            report_type="branded",
            format="json",
            account_id=None,  # type: ignore[arg-type]
            title=(f"{company_label} DR Report — {datetime.now(UTC).strftime('%Y-%m-%d')}"),
            content_json=json.dumps(content),
            generated_at=datetime.now(UTC),
        )
        db.add(report)
        await db.commit()
        await db.refresh(report)
        return report


report_generator = ReportGenerator()
