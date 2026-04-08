from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ActionType(str, Enum):
    RESTART_SERVICE = "restart_service"
    SCALE_SYSTEM = "scale_system"
    DEBUG_ISSUE = "debug_issue"
    NOTIFY_USER = "notify_user"
    IGNORE = "ignore"
    ISOLATE_SYSTEM = "isolate_system"


class Priority(int, Enum):
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class ServiceStatus(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"


class Service(BaseModel):
    name: str
    status: ServiceStatus
    latency_ms: float = Field(ge=0.0)
    load_pct: float = Field(ge=0.0, le=100.0)
    dependencies: List[str] = []
    downstream_impact: float = 0.0


class BusinessMetrics(BaseModel):
    revenue_loss: float = 0.0
    sla_violations: int = 0
    customer_satisfaction: float = Field(ge=0.0, le=1.0, default=1.0)
    collapse_score: float = Field(ge=0.0, le=1.0, default=1.0)
    system_stability: float = Field(ge=0.0, le=1.0, default=1.0)


class EnterpriseMetrics(BaseModel):
    """Enterprise-grade KPIs and compliance tracking."""
    mttr_target: float = 15.0  # minutes
    mttr_actual: float = 0.0
    sla_uptime_target: float = 99.95  # percent
    sla_uptime_actual: float = 100.0
    sla_violation_count: int = 0
    sla_violation_revenue_impact: float = 0.0
    compliance_violations: int = 0
    compliance_risk_score: float = 0.0  # 0.0 = compliant, 1.0 = critical risk
    regulatory_exposure: str = ""  # "pci|hipaa|gdpr|sox" comma-separated
    incident_response_cost: float = 0.0
    infrastructure_cost: float = 0.0
    total_cost_of_incident: float = 0.0
    team_fatigue_score: float = 0.0  # 0.0 = fresh, 1.0 = burned out
    alert_fatigue_count: int = 0  # false positives that erode trust
    customer_impact_tier: str = "low"  # low|medium|high|critical
    estimated_customers_affected: int = 0


class TimelineEvent(BaseModel):
    timestamp: float
    type: str
    description: str
    details: Dict[str, Any] = {}


class PostIncidentReview(BaseModel):
    id: str
    incident_id: str
    summary: str
    lessons_learned: List[str]
    recommendations: List[str]
    created_at: float


class Alert(BaseModel):
    id: str
    severity: str
    message: str
    service: str
    timestamp: float
    resolved: bool = False


class LogEntry(BaseModel):
    timestamp: float
    level: str
    service: str
    message: str
    metadata: Dict[str, Any] = {}


class Ticket(BaseModel):
    id: str
    customer_id: str
    severity: str
    subject: str
    body: str
    created_at: float
    escalated: bool = False


class SystemHealth(BaseModel):
    cpu_usage: float = Field(ge=0.0, le=100.0)
    memory_usage: float = Field(ge=0.0, le=100.0)
    latency_ms: float = Field(ge=0.0)
    uptime_pct: float = Field(ge=0.0, le=100.0)
    error_rate: float = Field(ge=0.0, le=100.0)
    active_nodes: int = Field(ge=0)
    total_nodes: int = Field(ge=1)


class Incident(BaseModel):
    id: str
    type: str
    severity: str
    description: str
    affected_services: List[str]
    started_at: float
    resolved: bool = False
    resolution_time: Optional[float] = None
    customer_impact_count: int = 0  # estimated affected users
    sla_breached: bool = False
    sla_target_minutes: int = 60
    escalation_level: int = 0  # 0=unescalated, 1=level1, 2=level2, 3=exec


class Team(BaseModel):
    """Incident response team info."""
    name: str
    specialty: str  # "infrastructure|database|security|application"
    fatigue_level: float = 0.0  # 0.0=fresh, 1.0=burned out
    available: bool = True
    response_time_minutes: int = 5
    expertise_match: float = Field(ge=0.0, le=1.0, default=0.5)  # how well this team handles incident type


class ChaosEvent(BaseModel):
    id: str
    type: str
    description: str
    triggered_at: float
    impact: str
    severity: str


class Observation(BaseModel):
    alerts: List[Alert]
    logs: List[LogEntry]
    tickets: List[Ticket]
    system_health: SystemHealth
    active_incidents: List[Incident]
    risk_level: RiskLevel
    time_elapsed: int
    chaos_events: List[ChaosEvent] = []
    step_count: int = 0
    services: List[Service] = []
    timeline: List[TimelineEvent] = []
    enterprise_metrics: Optional[Dict[str, Any]] = {}  # EnterpriseMetrics as dict
    teams: List[Team] = []  # available incident response teams
    reviews: List[PostIncidentReview] = []
    business_metrics: Optional[Dict[str, Any]] = {}  # BusinessMetrics as dict


class Action(BaseModel):
    type: ActionType
    target: str
    priority: Priority
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    parameters: Dict[str, Any] = {}


class RewardBreakdown(BaseModel):
    incident_resolution: float = 0.0
    prioritization_accuracy: float = 0.0
    speed_bonus: float = 0.0
    system_stability: float = 0.0
    customer_satisfaction: float = 0.0
    causality_bonus: float = 0.0
    confidence_penalty: float = 0.0
    business_penalty: float = 0.0
    collapse_penalty: float = 0.0
    cost_penalty: float = 0.0
    security_penalty: float = 0.0
    # Enterprise components
    sla_achievement: float = 0.0  # reward for staying within SLA
    team_coordination: float = 0.0  # proper team engagement
    escalation_appropriateness: float = 0.0  # escalate when needed
    compliance_risk_reduction: float = 0.0  # regulatory risk management
    cost_efficiency: float = 0.0  # cost-aware decisions
    customer_impact_mitigation: float = 0.0  # customer-focused actions
    total: float = 0.0


class StepResult(BaseModel):
    observation: Observation
    reward: float
    reward_breakdown: RewardBreakdown
    done: bool
    info: Dict[str, Any]
