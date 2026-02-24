from pydantic import BaseModel


class DashboardSummary(BaseModel):
    total_applications: int
    protected_applications: int
    at_risk_applications: int
    average_confidence: float
    active_alerts: int
    upcoming_tests: int
    estimated_monthly_cost: float


class ComplianceReport(BaseModel):
    application_name: str
    tier: str
    rpo_target: str
    rpo_actual: str
    rto_target: str
    last_test_date: str | None
    compliant: bool


class CostLineItem(BaseModel):
    description: str
    monthly: float


class CostBreakdown(BaseModel):
    snapshot_storage: CostLineItem | None = None
    cross_region_transfer: CostLineItem | None = None
    standby_infrastructure: CostLineItem | None = None
    standby_volumes: CostLineItem | None = None


class CostEstimate(BaseModel):
    application_id: str
    application_name: str
    tier: str
    breakdown: CostBreakdown
    total_monthly: float
    currency: str = "USD"


class TierCostComparison(BaseModel):
    tier: str
    total_monthly: float
    is_current: bool


class CostSummaryResponse(BaseModel):
    total_monthly: float
    application_costs: list[CostEstimate]
    currency: str = "USD"


# --- P2-G1: Executive Reports ---


class ReadinessComponent(BaseModel):
    label: str
    score: int
    max: int
    details: str


class ReadinessBreakdown(BaseModel):
    total_score: int
    components: dict[str, ReadinessComponent]
    application_id: str
    application_name: str | None = None
    tier: str | None = None


class GeneratedReportResponse(BaseModel):
    id: str
    report_type: str
    format: str
    account_id: str
    title: str
    content: dict
    generated_at: str
    created_at: str | None = None


class GeneratedReportListItem(BaseModel):
    id: str
    report_type: str
    format: str
    title: str
    generated_at: str


class GenerateReportRequest(BaseModel):
    account_id: str


# --- P2-G2: Operational Dashboard ---


class SnapshotMetrics(BaseModel):
    total_snapshots: int
    available: int
    failed: int
    pending: int
    last_24h: int
    last_1h: int
    success_rate: float


class StorageMetrics(BaseModel):
    total_storage_gb: int
    recent_7d_gb: int
    previous_7d_gb: int
    growth_gb: int
    growth_trend: str


class AgentInfo(BaseModel):
    id: str
    vsi_id: str
    region: str
    status: str
    last_heartbeat: str | None


class AgentHealthMetrics(BaseModel):
    total_agents: int
    online: int
    offline: int
    avg_heartbeat_age_seconds: float | None
    agents: list[AgentInfo]


class EventTimelineEntry(BaseModel):
    timestamp: str | None
    event_type: str
    subtype: str
    title: str
    application_name: str
    status: str
    severity: str
