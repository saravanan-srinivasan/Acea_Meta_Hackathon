import time
import uuid
from typing import Dict, Any
from env.models import (
    Alert, LogEntry, Ticket, SystemHealth, Incident, Observation, RiskLevel,
    Service, ServiceStatus
)


def _now():
    return time.time()


TASKS: Dict[str, Dict[str, Any]] = {
    "easy": {
        "name": "Single Service Degradation",
        "description": "A single microservice is experiencing elevated error rates. Diagnose and resolve.",
        "difficulty": "easy",
        "max_steps": 10,
        # Enterprise metadata
        "sla_targets": {"uptime_pct": 99.9, "response_time_ms": 500, "error_rate_max": 0.1},
        "customer_impact_tier": "medium",  # low|medium|high|critical
        "estimated_affected_customers": 450,
        "compliance_requirements": ["pci"],  # Payment Card Industry for payment service
        "regulatory_exposure": "$5k-$25k per breach",
        "incident_cost_baseline": 1200.0,  # $ per minute
        "required_teams": ["sre", "backend"],
        "escalation_triggers": {"30min_no_progress": True, "customer_tickets>5": True},
        "initial_state": {
            "alerts": [
                Alert(
                    id="alert-001",
                    severity="high",
                    message="Error rate on payment-service exceeded 15% threshold (current: 23%)",
                    service="payment-service",
                    timestamp=_now() - 120,
                ),
                Alert(
                    id="alert-002",
                    severity="medium",
                    message="Average response time on payment-service: 2.4s (SLA: 500ms)",
                    service="payment-service",
                    timestamp=_now() - 90,
                ),
            ],
            "logs": [
                LogEntry(
                    timestamp=_now() - 115,
                    level="ERROR",
                    service="payment-service",
                    message="Connection pool exhausted: all 50 connections in use",
                    metadata={"trace_id": "abc123def456", "region": "us-east-1"},
                ),
                LogEntry(
                    timestamp=_now() - 100,
                    level="ERROR",
                    service="payment-service",
                    message="Timeout after 30000ms waiting for postgres-primary",
                    metadata={"trace_id": "xyz789uvw012", "region": "us-east-1"},
                ),
                LogEntry(
                    timestamp=_now() - 80,
                    level="WARN",
                    service="payment-service",
                    message="Circuit breaker transitioning to HALF_OPEN state",
                    metadata={"trace_id": "mno345pqr678", "region": "us-east-1"},
                ),
            ],
            "tickets": [
                Ticket(
                    id="TKT-1001",
                    customer_id="CUST-4821",
                    severity="high",
                    subject="Unable to complete checkout — payment failing",
                    body="Getting 'Payment processing failed' for the last 10 minutes. Order ID: ORD-88471.",
                    created_at=_now() - 95,
                ),
            ],
            "system_health": SystemHealth(
                cpu_usage=72.0,
                memory_usage=58.0,
                latency_ms=2400.0,
                uptime_pct=97.2,
                error_rate=23.0,
                active_nodes=6,
                total_nodes=8,
            ),
            "active_incidents": [
                Incident(
                    id="INC-2001",
                    type="service_degradation",
                    severity="high",
                    description="payment-service experiencing high error rate and latency",
                    affected_services=["payment-service", "checkout-service"],
                    started_at=_now() - 120,
                    customer_impact_count=450,
                    sla_target_minutes=15,
                )
            ],
            "services": [
                Service(name="api-gateway", status=ServiceStatus.DEGRADED, latency_ms=1800.0, load_pct=76.0, dependencies=["auth-service", "payment-service", "redis-cache"]),
                Service(name="auth-service", status=ServiceStatus.HEALTHY, latency_ms=320.0, load_pct=45.0, dependencies=["postgres-primary"]),
                Service(name="payment-service", status=ServiceStatus.DEGRADED, latency_ms=1200.0, load_pct=82.0, dependencies=["postgres-primary", "redis-cache"]),
                Service(name="postgres-primary", status=ServiceStatus.HEALTHY, latency_ms=220.0, load_pct=62.0, dependencies=[]),
                Service(name="redis-cache", status=ServiceStatus.HEALTHY, latency_ms=60.0, load_pct=38.0, dependencies=[]),
            ],
            "incident_root_causes": {"INC-2001": "payment-service"},
            "risk_level": RiskLevel.HIGH,
            "chaos_difficulty": "easy",
        },
        "optimal_actions": ["restart_service", "debug_issue", "notify_user"],
        "resolution_target": "payment-service",
    },

    "medium": {
        "name": "Multi-Service Cascade Failure",
        "description": "Database slowdown is cascading to multiple services. Prioritize and contain.",
        "difficulty": "medium",
        "max_steps": 15,
        # Enterprise metadata
        "sla_targets": {"uptime_pct": 99.99, "response_time_ms": 200, "error_rate_max": 0.05},
        "customer_impact_tier": "high",
        "estimated_affected_customers": 2800,
        "compliance_requirements": ["pci", "sox"],  # SOX for financial transactions
        "regulatory_exposure": "$50k-$250k per incident hour",
        "incident_cost_baseline": 4500.0,  # $ per minute
        "required_teams": ["sre", "backend", "database"],
        "escalation_triggers": {"15min_no_progress": True, "customer_tickets>10": True, "revenue_loss>10k": True},
        "initial_state": {
            "alerts": [
                Alert(id="alert-101", severity="critical",
                      message="postgres-primary: replication lag 48s (threshold: 5s)",
                      service="postgres-primary", timestamp=_now() - 300),
                Alert(id="alert-102", severity="high",
                      message="api-gateway: p99 latency 8.2s (SLA: 1s)",
                      service="api-gateway", timestamp=_now() - 240),
                Alert(id="alert-103", severity="high",
                      message="order-service: error rate 41%",
                      service="order-service", timestamp=_now() - 200),
                Alert(id="alert-104", severity="medium",
                      message="inventory-service: connection pool 94% utilized",
                      service="inventory-service", timestamp=_now() - 150),
                Alert(id="alert-105", severity="medium",
                      message="redis-cache: eviction rate spiking (12k/s)",
                      service="redis-cache", timestamp=_now() - 100),
            ],
            "logs": [
                LogEntry(timestamp=_now()-290, level="ERROR", service="postgres-primary",
                         message="WAL sender process terminated: connection timed out",
                         metadata={"trace_id": "db001", "region": "us-east-1"}),
                LogEntry(timestamp=_now()-250, level="ERROR", service="order-service",
                         message="Deadlock detected: transaction rolled back after 3 retries",
                         metadata={"trace_id": "ord002", "region": "us-east-1"}),
                LogEntry(timestamp=_now()-220, level="WARN", service="api-gateway",
                         message="Upstream timeout: order-service failed health check",
                         metadata={"trace_id": "gw003", "region": "us-east-1"}),
                LogEntry(timestamp=_now()-180, level="ERROR", service="inventory-service",
                         message="Unable to acquire connection within 10000ms",
                         metadata={"trace_id": "inv004", "region": "eu-west-2"}),
                LogEntry(timestamp=_now()-120, level="ERROR", service="notification-service",
                         message="Failed to deliver 1,247 order confirmations",
                         metadata={"trace_id": "ntf005", "region": "us-east-1"}),
            ],
            "tickets": [
                Ticket(id="TKT-2001", customer_id="CUST-1122", severity="high",
                       subject="Orders stuck in 'Processing' for 30 minutes",
                       body="3 orders placed but none confirmed. Charged but no email confirmation.",
                       created_at=_now()-260, escalated=False),
                Ticket(id="TKT-2002", customer_id="CUST-3344", severity="critical",
                       subject="URGENT: $50k B2B order failing — blocking our operations",
                       body="Bulk order ORD-99821 is failing. Our warehouse is waiting. This is a SLA breach.",
                       created_at=_now()-180, escalated=True),
                Ticket(id="TKT-2003", customer_id="CUST-5566", severity="medium",
                       subject="Inventory showing wrong stock levels",
                       body="Items showing 'In Stock' but checkout fails with inventory error.",
                       created_at=_now()-90),
            ],
            "system_health": SystemHealth(
                cpu_usage=89.0,
                memory_usage=81.0,
                latency_ms=8200.0,
                uptime_pct=88.4,
                error_rate=41.0,
                active_nodes=5,
                total_nodes=10,
            ),
            "active_incidents": [
                Incident(id="INC-3001", type="database_degradation", severity="critical",
                         description="postgres-primary replication lag causing cascading failures",
                         affected_services=["postgres-primary", "order-service", "inventory-service"],
                         started_at=_now()-300,
                         customer_impact_count=2800,
                         sla_target_minutes=10),
                Incident(id="INC-3002", type="api_degradation", severity="high",
                         description="api-gateway latency SLA breach due to upstream failures",
                         affected_services=["api-gateway", "order-service"],
                         started_at=_now()-240,
                         customer_impact_count=2200,
                         sla_target_minutes=15),
            ],
            "services": [
                Service(name="api-gateway", status=ServiceStatus.DEGRADED, latency_ms=9800.0, load_pct=94.0, dependencies=["auth-service", "payment-service", "inventory-service"]),
                Service(name="auth-service", status=ServiceStatus.DEGRADED, latency_ms=420.0, load_pct=74.0, dependencies=["postgres-primary"]),
                Service(name="order-service", status=ServiceStatus.DEGRADED, latency_ms=1120.0, load_pct=88.0, dependencies=["postgres-primary", "redis-cache"]),
                Service(name="inventory-service", status=ServiceStatus.DEGRADED, latency_ms=760.0, load_pct=85.0, dependencies=["postgres-primary"]),
                Service(name="postgres-primary", status=ServiceStatus.DEGRADED, latency_ms=1800.0, load_pct=96.0, dependencies=["redis-cache"]),
                Service(name="redis-cache", status=ServiceStatus.HEALTHY, latency_ms=70.0, load_pct=52.0, dependencies=[]),
            ],
            "incident_root_causes": {
                "INC-3001": "postgres-primary",
                "INC-3002": "api-gateway",
            },
            "risk_level": RiskLevel.CRITICAL,
            "chaos_difficulty": "medium",
        },
        "optimal_actions": ["isolate_system", "scale_system", "debug_issue", "restart_service", "notify_user"],
        "resolution_target": "postgres-primary",
    },

    "hard": {
        "name": "Triple-Threat Crisis: Failure + Breach + Escalation",
        "description": "Simultaneous infrastructure failure, active security breach, and executive escalation. Sequence matters.",
        "difficulty": "hard",
        "max_steps": 20,
        # Enterprise metadata
        "sla_targets": {"uptime_pct": 99.999, "response_time_ms": 100, "error_rate_max": 0.01},
        "customer_impact_tier": "critical",
        "estimated_affected_customers": 12000,
        "compliance_requirements": ["pci", "hipaa", "sox", "gdpr"],  # Maximum compliance scope
        "regulatory_exposure": "$250k-$5M+ per incident (GDPR fines 4% revenue, HIPAA HHS penalties...)",
        "incident_cost_baseline": 12000.0,  # $ per minute
        "required_teams": ["sre", "backend", "database", "security", "ciso", "legal"],
        "escalation_triggers": {"5min_no_progress": True, "customer_tickets>50": True, "revenue_loss>50k": True, "security_breach": True},
        "initial_state": {
            "alerts": [
                Alert(id="alert-201", severity="critical",
                      message="[SECURITY] Unauthorized API access from IP 185.220.101.47 — 14,000 req/min",
                      service="auth-service", timestamp=_now()-600),
                Alert(id="alert-202", severity="critical",
                      message="us-east-1 primary cluster: 4/10 nodes DOWN — quorum at risk",
                      service="k8s-cluster-use1", timestamp=_now()-540),
                Alert(id="alert-203", severity="critical",
                      message="payment-gateway: TLS handshake failures spiking (3,200/min)",
                      service="payment-gateway", timestamp=_now()-480),
                Alert(id="alert-204", severity="high",
                      message="[SECURITY] Anomalous data export: 2.1GB from user-db in 4 minutes",
                      service="user-db", timestamp=_now()-420),
                Alert(id="alert-205", severity="high",
                      message="CDN origin: 502 errors at 67% (DDoS pattern detected)",
                      service="cdn-origin", timestamp=_now()-360),
                Alert(id="alert-206", severity="high",
                      message="PagerDuty: CEO/CTO bridge opened by VP Engineering",
                      service="pagerduty", timestamp=_now()-300),
            ],
            "logs": [
                LogEntry(timestamp=_now()-590, level="ERROR", service="auth-service",
                         message="SECURITY: JWT tokens generated for non-existent user IDs (2,847 anomalous tokens)",
                         metadata={"trace_id": "sec001", "region": "us-east-1", "ip": "185.220.101.47"}),
                LogEntry(timestamp=_now()-530, level="ERROR", service="k8s-cluster-use1",
                         message="Node eviction: app-worker-07 NotReady for 5m23s — workloads rescheduled",
                         metadata={"trace_id": "k8s002", "region": "us-east-1"}),
                LogEntry(timestamp=_now()-470, level="ERROR", service="payment-gateway",
                         message="Certificate chain validation FAILED: OCSP responder unreachable",
                         metadata={"trace_id": "pay003", "region": "us-east-1"}),
                LogEntry(timestamp=_now()-410, level="ERROR", service="user-db",
                         message="SECURITY ALERT: SELECT * FROM users executed 847 times in 3 minutes from 10.0.4.89",
                         metadata={"trace_id": "sec004", "region": "us-east-1", "internal_ip": "10.0.4.89"}),
                LogEntry(timestamp=_now()-350, level="ERROR", service="cdn-origin",
                         message="Rate limiter bypassed: 847 unique IPs, rotating User-Agent strings",
                         metadata={"trace_id": "cdn005", "region": "global"}),
                LogEntry(timestamp=_now()-290, level="ERROR", service="billing-service",
                         message="Failed to process 1,847 subscription renewals — payment-gateway timeout",
                         metadata={"trace_id": "bil006", "region": "us-east-1"}),
            ],
            "tickets": [
                Ticket(id="TKT-3001", customer_id="CEO-OFFICE", severity="critical",
                       subject="[EXECUTIVE BRIDGE] Full platform outage — board presentation in 2 hours",
                       body="CEO is on a live bridge. Full outage. Board deck requires live demo at 14:00 EST. Fix NOW.",
                       created_at=_now()-295, escalated=True),
                Ticket(id="TKT-3002", customer_id="LEGAL-DEPT", severity="critical",
                       subject="Potential GDPR breach — notify DPA within 72h",
                       body="Legal is monitoring. If user-db was exfiltrated, we must notify the Data Protection Authority within 72 hours. Confirm scope.",
                       created_at=_now()-250, escalated=True),
                Ticket(id="TKT-3003", customer_id="ENTERPRISE-001",
                       severity="critical",
                       subject="Full service unavailability — activating force majeure clause",
                       body="Our contract mandates 99.9% uptime. Current outage is 9 minutes. Legal is reviewing our SLA breach clauses.",
                       created_at=_now()-200, escalated=True),
                Ticket(id="TKT-3004", customer_id="CUST-8821", severity="high",
                       subject="Payment declined — card charged but no confirmation",
                       body="Card was charged $847 but getting error page. This is fraud territory.",
                       created_at=_now()-150),
            ],
            "system_health": SystemHealth(
                cpu_usage=96.0,
                memory_usage=91.0,
                latency_ms=15000.0,
                uptime_pct=61.0,
                error_rate=67.0,
                active_nodes=6,
                total_nodes=10,
            ),
            "active_incidents": [
                Incident(id="INC-4001", type="security_breach", severity="critical",
                         description="Active credential stuffing + data exfiltration from user-db",
                         affected_services=["auth-service", "user-db", "payment-gateway"],
                         started_at=_now()-600),
                Incident(id="INC-4002", type="infrastructure_failure", severity="critical",
                         description="K8s cluster quorum at risk — 40% node loss in us-east-1",
                         affected_services=["k8s-cluster-use1", "app-workers", "api-gateway"],
                         started_at=_now()-540),
                Incident(id="INC-4003", type="ddos_attack", severity="high",
                         description="DDoS attack via CDN — 67% error rate on all public endpoints",
                         affected_services=["cdn-origin", "load-balancer", "api-gateway"],
                         started_at=_now()-360),
                Incident(id="INC-4004", type="executive_escalation", severity="high",
                         description="CEO/CTO/Legal on bridge — board demo at risk",
                         affected_services=["all"],
                         started_at=_now()-295),
            ],
            "services": [
                Service(name="api-gateway", status=ServiceStatus.DEGRADED, latency_ms=16000.0, load_pct=98.0, dependencies=["auth-service", "payment-service", "user-db"]),
                Service(name="auth-service", status=ServiceStatus.DOWN, latency_ms=23000.0, load_pct=100.0, dependencies=["user-db"]),
                Service(name="payment-service", status=ServiceStatus.DEGRADED, latency_ms=14500.0, load_pct=96.0, dependencies=["user-db", "redis-cache"]),
                Service(name="user-db", status=ServiceStatus.DEGRADED, latency_ms=13200.0, load_pct=92.0, dependencies=["postgres-primary"]),
                Service(name="postgres-primary", status=ServiceStatus.DEGRADED, latency_ms=9800.0, load_pct=89.0, dependencies=["redis-cache"]),
                Service(name="redis-cache", status=ServiceStatus.DEGRADED, latency_ms=520.0, load_pct=87.0, dependencies=[]),
            ],
            "incident_root_causes": {
                "INC-4001": "auth-service",
                "INC-4002": "postgres-primary",
                "INC-4003": "cdn-origin",
            },
            "risk_level": RiskLevel.CRITICAL,
            "chaos_difficulty": "hard",
        },
        "optimal_actions": [
            "isolate_system",    # isolate auth-service first (breach)
            "isolate_system",    # isolate user-db (data exfil)
            "scale_system",      # scale k8s cluster
            "restart_service",   # restart payment-gateway
            "notify_user",       # executive comms
            "debug_issue",       # root cause analysis
            "notify_user",       # legal notification
        ],
        "resolution_target": "auth-service",
    },
}


def get_task(difficulty: str) -> Dict[str, Any]:
    """Return a task definition by difficulty."""
    if difficulty not in TASKS:
        raise ValueError(f"Unknown difficulty: {difficulty}. Choose from {list(TASKS.keys())}")
    return TASKS[difficulty]


def build_initial_observation(task: Dict[str, Any]) -> Observation:
    """Build the initial Observation from task state."""
    state = task["initial_state"]
    return Observation(
        alerts=state["alerts"],
        logs=state["logs"],
        tickets=state["tickets"],
        system_health=state["system_health"],
        active_incidents=state["active_incidents"],
        risk_level=state["risk_level"],
        time_elapsed=0,
        chaos_events=[],
        step_count=0,
        services=state.get("services", []),
        timeline=[
            {
                "timestamp": time.time(),
                "type": "episode_start",
                "description": "Episode initialized",
                "details": {
                    "difficulty": state.get("difficulty"),
                    "root_causes": list(state.get("incident_root_causes", {}).values()),
                },
            }
        ],
    )
