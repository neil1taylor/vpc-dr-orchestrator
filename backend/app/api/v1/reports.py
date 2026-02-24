import io
import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.alert import Alert
from app.models.application import Application
from app.models.generated_report import GeneratedReport
from app.models.replication_schedule import ReplicationSchedule
from app.schemas.report import (
    AgentHealthMetrics,
    ComplianceReport,
    CostEstimate,
    CostSummaryResponse,
    DashboardSummary,
    EventTimelineEntry,
    GeneratedReportListItem,
    GeneratedReportResponse,
    GenerateReportRequest,
    ReadinessBreakdown,
    SnapshotMetrics,
    StorageMetrics,
)
from app.services.confidence_service import confidence_service
from app.services.cost import CostEstimator
from app.services.metrics_collector import metrics_collector
from app.services.replication import ReplicationManager
from app.services.report_generator import report_generator

router = APIRouter(prefix="/reports", tags=["reports"])
replication_manager = ReplicationManager()
cost_estimator = CostEstimator()


@router.get("/dashboard", response_model=DashboardSummary)
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    total_result = await db.execute(select(func.count(Application.id)))
    total_applications = total_result.scalar_one()

    # Protected: apps with a schedule AND at least one snapshot
    protected_result = await db.execute(
        select(func.count(ReplicationSchedule.id)).where(
            ReplicationSchedule.last_snapshot_at.is_not(None)
        )
    )
    protected_applications = protected_result.scalar_one()

    # At risk: apps with schedule but RPO exceeded (use service for accuracy)
    statuses = await replication_manager.get_all_replication_status(db)
    at_risk_applications = sum(
        1 for s in statuses if s["status"] == "at_risk"
    )

    avg_result = await db.execute(select(func.avg(Application.confidence_score)))
    avg_raw = avg_result.scalar_one()
    average_confidence = round(float(avg_raw), 1) if avg_raw is not None else 0.0

    alerts_result = await db.execute(
        select(func.count(Alert.id)).where(Alert.status == "active")
    )
    active_alerts = alerts_result.scalar_one()

    # Calculate total estimated monthly cost
    apps_result = await db.execute(select(Application))
    apps = apps_result.scalars().all()
    total_cost = 0.0
    for app in apps:
        estimate = await cost_estimator.estimate(app.id, db)
        total_cost += estimate.get("total_monthly", 0.0)

    return DashboardSummary(
        total_applications=total_applications,
        protected_applications=protected_applications,
        at_risk_applications=at_risk_applications,
        average_confidence=average_confidence,
        active_alerts=active_alerts,
        upcoming_tests=0,
        estimated_monthly_cost=round(total_cost, 2),
    )


@router.get("/cost-summary", response_model=CostSummaryResponse)
async def get_cost_summary(db: AsyncSession = Depends(get_db)):
    """Get cost summary for all applications."""
    result = await db.execute(select(Application))
    apps = result.scalars().all()

    application_costs = []
    total_monthly = 0.0
    for app in apps:
        estimate = await cost_estimator.estimate(app.id, db)
        total_monthly += estimate.get("total_monthly", 0.0)
        application_costs.append(CostEstimate(**estimate))

    return CostSummaryResponse(
        total_monthly=round(total_monthly, 2),
        application_costs=application_costs,
    )


@router.get("/compliance", response_model=list[ComplianceReport])
async def get_compliance_report():
    return []


# --- P2-G1: Executive Reports ---


@router.post("/generate/executive", response_model=GeneratedReportResponse)
async def generate_executive_report(
    body: GenerateReportRequest, db: AsyncSession = Depends(get_db)
):
    """Generate an executive DR summary report."""
    report = await report_generator.generate_executive_report(
        UUID(body.account_id), db
    )
    return GeneratedReportResponse(
        id=str(report.id),
        report_type=report.report_type,
        format=report.format,
        account_id=str(report.account_id),
        title=report.title,
        content=json.loads(report.content_json),
        generated_at=report.generated_at.isoformat(),
        created_at=report.created_at.isoformat() if report.created_at else None,
    )


@router.post("/generate/compliance", response_model=GeneratedReportResponse)
async def generate_compliance_report_full(
    body: GenerateReportRequest, db: AsyncSession = Depends(get_db)
):
    """Generate a compliance report with RPO/RTO tracking."""
    report = await report_generator.generate_compliance_report(
        UUID(body.account_id), db
    )
    return GeneratedReportResponse(
        id=str(report.id),
        report_type=report.report_type,
        format=report.format,
        account_id=str(report.account_id),
        title=report.title,
        content=json.loads(report.content_json),
        generated_at=report.generated_at.isoformat(),
        created_at=report.created_at.isoformat() if report.created_at else None,
    )


@router.post("/generate/cost", response_model=GeneratedReportResponse)
async def generate_cost_report(
    body: GenerateReportRequest, db: AsyncSession = Depends(get_db)
):
    """Generate a cost analysis report."""
    report = await report_generator.generate_cost_report(
        UUID(body.account_id), db
    )
    return GeneratedReportResponse(
        id=str(report.id),
        report_type=report.report_type,
        format=report.format,
        account_id=str(report.account_id),
        title=report.title,
        content=json.loads(report.content_json),
        generated_at=report.generated_at.isoformat(),
        created_at=report.created_at.isoformat() if report.created_at else None,
    )


@router.get("/generated", response_model=list[GeneratedReportListItem])
async def list_generated_reports(
    account_id: str = Query(...),
    report_type: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """List previously generated reports for an account."""
    query = select(GeneratedReport).where(
        GeneratedReport.account_id == UUID(account_id)
    )
    if report_type:
        query = query.where(GeneratedReport.report_type == report_type)
    query = query.order_by(GeneratedReport.generated_at.desc())

    result = await db.execute(query)
    reports = result.scalars().all()

    return [
        GeneratedReportListItem(
            id=str(r.id),
            report_type=r.report_type,
            format=r.format,
            title=r.title,
            generated_at=r.generated_at.isoformat(),
        )
        for r in reports
    ]


@router.get("/generated/{report_id}", response_model=GeneratedReportResponse)
async def get_generated_report(
    report_id: str, db: AsyncSession = Depends(get_db)
):
    """Retrieve a specific generated report."""
    result = await db.execute(
        select(GeneratedReport).where(GeneratedReport.id == UUID(report_id))
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    return GeneratedReportResponse(
        id=str(report.id),
        report_type=report.report_type,
        format=report.format,
        account_id=str(report.account_id),
        title=report.title,
        content=json.loads(report.content_json),
        generated_at=report.generated_at.isoformat(),
        created_at=report.created_at.isoformat() if report.created_at else None,
    )


@router.get("/generated/{report_id}/download")
async def download_generated_report(
    report_id: str,
    format: str = Query("json", pattern="^(json|pdf)$"),
    db: AsyncSession = Depends(get_db),
):
    """Download a generated report as JSON or PDF.

    Query params:
        format: "json" (default) or "pdf"
    """
    result = await db.execute(
        select(GeneratedReport).where(GeneratedReport.id == UUID(report_id))
    )
    report = result.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    safe_title = report.title.replace(" ", "_").replace("/", "-")

    if format == "pdf":
        try:
            pdf_bytes = await report_generator.export_report_pdf(UUID(report_id), db)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))

        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_title}.pdf"',
            },
        )

    # Default: JSON download
    content = json.loads(report.content_json)
    json_bytes = json.dumps(content, indent=2).encode("utf-8")
    return StreamingResponse(
        io.BytesIO(json_bytes),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{safe_title}.json"',
        },
    )


@router.get("/readiness/{application_id}", response_model=ReadinessBreakdown)
async def get_readiness_breakdown(
    application_id: str, db: AsyncSession = Depends(get_db)
):
    """Get detailed readiness breakdown for an application."""
    breakdown = await confidence_service.get_readiness_breakdown(
        UUID(application_id), db
    )
    return ReadinessBreakdown(**breakdown)


# --- P2-G2: Operational Dashboard Metrics ---


@router.get("/metrics/snapshots", response_model=SnapshotMetrics)
async def get_snapshot_metrics(
    account_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Get snapshot metrics for an account."""
    data = await metrics_collector.get_snapshot_metrics(UUID(account_id), db)
    return SnapshotMetrics(**data)


@router.get("/metrics/storage", response_model=StorageMetrics)
async def get_storage_metrics(
    account_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Get storage consumption metrics for an account."""
    data = await metrics_collector.get_storage_metrics(UUID(account_id), db)
    return StorageMetrics(**data)


@router.get("/metrics/agents", response_model=AgentHealthMetrics)
async def get_agent_health_metrics(
    account_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Get DR agent health metrics for an account."""
    data = await metrics_collector.get_agent_health(UUID(account_id), db)
    return AgentHealthMetrics(**data)


@router.get("/metrics/events", response_model=list[EventTimelineEntry])
async def get_event_timeline(
    account_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    """Get recent events timeline for an account."""
    events = await metrics_collector.get_event_timeline(UUID(account_id), db)
    return [EventTimelineEntry(**e) for e in events]


# --- P3: Anomaly Detection ---


@router.get("/anomalies")
async def get_anomalies(
    application_id: str | None = Query(None),
    resolved: bool = Query(False),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List detected anomalies, optionally filtered by application."""
    from app.services.anomaly_detector import anomaly_detector

    app_uuid = UUID(application_id) if application_id else None
    items = await anomaly_detector.get_anomalies(
        db, application_id=app_uuid, resolved=resolved, limit=limit
    )
    return {"items": items, "total": len(items)}


@router.post("/anomalies/{anomaly_id}/resolve")
async def resolve_anomaly(
    anomaly_id: str, db: AsyncSession = Depends(get_db)
):
    """Mark an anomaly as resolved."""
    from app.services.anomaly_detector import anomaly_detector

    success = await anomaly_detector.resolve_anomaly(UUID(anomaly_id), db)
    if not success:
        raise HTTPException(status_code=404, detail="Anomaly not found")
    return {"status": "resolved", "anomaly_id": anomaly_id}


@router.post("/anomalies/detect")
async def run_anomaly_detection(db: AsyncSession = Depends(get_db)):
    """Trigger anomaly detection (typically called by a scheduler)."""
    from app.services.anomaly_detector import anomaly_detector

    result = await anomaly_detector.detect_anomalies(db)
    return result


@router.post("/anomalies/update-baselines")
async def update_baselines(db: AsyncSession = Depends(get_db)):
    """Recalculate resource baselines (typically called by a scheduler)."""
    from app.services.anomaly_detector import anomaly_detector

    result = await anomaly_detector.update_baselines(db)
    return result


@router.get("/anomalies/baselines/{resource_id}")
async def get_resource_baselines(
    resource_id: str, db: AsyncSession = Depends(get_db)
):
    """Get statistical baselines for a specific resource."""
    from app.services.anomaly_detector import anomaly_detector

    baselines = await anomaly_detector.get_resource_baselines(
        UUID(resource_id), db
    )
    return {"baselines": baselines}


# --- P3: AI-Powered Features ---


@router.post("/ai/generate-runbook/{application_id}")
async def ai_generate_runbook(
    application_id: str, db: AsyncSession = Depends(get_db)
):
    """Generate an AI-powered recovery runbook for an application."""
    from app.services.ai_assist import AIAssist

    ai = AIAssist()
    result = await ai.generate_runbook(UUID(application_id), db)
    return result


@router.post("/ai/optimize-runbook/{runbook_id}")
async def ai_optimize_runbook(
    runbook_id: str, db: AsyncSession = Depends(get_db)
):
    """Get AI optimization suggestions for an existing runbook."""
    from app.services.ai_assist import AIAssist

    ai = AIAssist()
    result = await ai.optimize_runbook(UUID(runbook_id), db)
    return result


@router.get("/ai/explain-plan/{application_id}")
async def ai_explain_plan(
    application_id: str, db: AsyncSession = Depends(get_db)
):
    """Get a natural-language explanation of the recovery plan."""
    from app.services.ai_assist import AIAssist

    ai = AIAssist()
    result = await ai.explain_recovery_plan(UUID(application_id), db)
    return result


@router.get("/ai/cost-recommendations")
async def ai_cost_recommendations(db: AsyncSession = Depends(get_db)):
    """Get AI-powered cost optimization recommendations."""
    result = await cost_estimator.get_ai_recommendations(db)
    return {"recommendations": result}


@router.get("/ai/usage-patterns")
async def ai_usage_patterns(db: AsyncSession = Depends(get_db)):
    """Analyze snapshot usage patterns for scheduling optimization."""
    result = await cost_estimator.analyze_usage_patterns(db)
    return result


@router.get("/ai/cost-prediction")
async def ai_cost_prediction(
    months: int = Query(6, ge=1, le=24),
    db: AsyncSession = Depends(get_db),
):
    """Predict cost growth over the next N months."""
    result = await cost_estimator.predict_cost_growth(db, months=months)
    return result
