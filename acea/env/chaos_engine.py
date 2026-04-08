import random
import time
import uuid
from typing import List, Tuple, Dict
from env.models import (
    ChaosEvent, Alert, Incident, SystemHealth, Ticket, LogEntry
)


CHAOS_CATALOG = [
    {
        "type": "server_crash",
        "description": "Primary application server {target} crashed unexpectedly",
        "impact": "Service {target} is completely unavailable",
        "severity": "critical",
        "base_prob": 0.15,
        "targets": ["app-server-01", "app-server-02", "api-gateway"],
        "health_impact": {"cpu_usage": 20, "error_rate": 40, "uptime_pct": -15},
    },
    {
        "type": "security_breach",
        "description": "Suspicious access pattern detected on {target}",
        "impact": "Potential data exfiltration from {target}",
        "severity": "critical",
        "base_prob": 0.12,
        "targets": ["auth-service", "user-db", "payment-gateway"],
        "health_impact": {"latency_ms": 150, "error_rate": 10},
    },
    {
        "type": "traffic_spike",
        "description": "Traffic spike 10x normal on {target}",
        "impact": "Degraded performance across {target}, possible cascading failure",
        "severity": "high",
        "base_prob": 0.20,
        "targets": ["api-gateway", "load-balancer", "cdn"],
        "health_impact": {"cpu_usage": 35, "latency_ms": 200, "error_rate": 15},
    },
    {
        "type": "database_outage",
        "description": "Primary database {target} is unresponsive",
        "impact": "All writes to {target} are failing. Read replicas degraded.",
        "severity": "critical",
        "base_prob": 0.14,
        "targets": ["postgres-primary", "mongo-cluster", "redis-cache"],
        "health_impact": {"error_rate": 60, "latency_ms": 500, "uptime_pct": -10},
    },
    {
        "type": "customer_escalation",
        "description": "VIP customer {target} escalated to C-suite",
        "impact": "Executive pressure; SLA breach risk imminent",
        "severity": "high",
        "base_prob": 0.16,
        "targets": ["ACME-Corp", "Goldman-Sachs-LLC", "FortuneCo-500"],
        "health_impact": {},
    },
    {
        "type": "memory_leak",
        "description": "Memory leak detected in {target} — heap exhaustion imminent",
        "impact": "OOM kill risk on {target} within minutes",
        "severity": "high",
        "base_prob": 0.17,
        "targets": ["worker-service", "batch-processor", "ml-inference"],
        "health_impact": {"memory_usage": 30, "latency_ms": 80},
    },
    {
        "type": "cert_expiry",
        "description": "TLS certificate on {target} expires in < 1 hour",
        "impact": "HTTPS connections will fail on {target}",
        "severity": "medium",
        "base_prob": 0.15,
        "targets": ["api.company.com", "auth.company.com", "payments.company.com"],
        "health_impact": {"error_rate": 5},
    },
    {
        "type": "network_partition",
        "description": "Network partition detected between {target} and replicas",
        "impact": "Split-brain risk; data consistency compromised",
        "severity": "critical",
        "base_prob": 0.12,
        "targets": ["us-east-1", "eu-west-2", "ap-south-1"],
        "health_impact": {"latency_ms": 300, "error_rate": 25, "uptime_pct": -5},
    },
]


class ChaosEngine:
    def __init__(self, difficulty: str = "medium"):
        self.difficulty = difficulty
        self.step_count = 0
        self.chaos_history: List[ChaosEvent] = []
        self.base_multiplier = {"easy": 0.4, "medium": 1.0, "hard": 2.2}[difficulty]
        self.difficulty_multiplier = self.base_multiplier

    def tick(self, step: int) -> Tuple[List[ChaosEvent], List[Alert], List[Incident], dict]:
        """Run chaos engine for one step. Returns new events, alerts, incidents, health_delta."""
        self.step_count = step
        new_events: List[ChaosEvent] = []
        new_alerts: List[Alert] = []
        new_incidents: List[Incident] = []
        health_delta: dict = {}

        # Difficulty ramps up over time
        time_ramp = 1.0 + (step / 20.0)
        effective_multiplier = self.difficulty_multiplier * min(time_ramp, 3.0)

        for chaos_def in CHAOS_CATALOG:
            prob = chaos_def["base_prob"] * effective_multiplier
            if random.random() < prob:
                target = random.choice(chaos_def["targets"])
                event_id = f"chaos-{uuid.uuid4().hex[:8]}"
                now = time.time()

                event = ChaosEvent(
                    id=event_id,
                    type=chaos_def["type"],
                    description=chaos_def["description"].format(target=target),
                    triggered_at=now,
                    impact=chaos_def["impact"].format(target=target),
                    severity=chaos_def["severity"],
                )
                new_events.append(event)
                self.chaos_history.append(event)

                # Generate alert
                alert = Alert(
                    id=f"alert-{uuid.uuid4().hex[:8]}",
                    severity=chaos_def["severity"],
                    message=f"[CHAOS] {event.description}",
                    service=target,
                    timestamp=now,
                )
                new_alerts.append(alert)

                # Generate incident for critical/high
                if chaos_def["severity"] in ("critical", "high"):
                    incident = Incident(
                        id=f"inc-{uuid.uuid4().hex[:8]}",
                        type=chaos_def["type"],
                        severity=chaos_def["severity"],
                        description=event.impact,
                        affected_services=[target],
                        started_at=now,
                    )
                    new_incidents.append(incident)

                # Accumulate health deltas
                for k, v in chaos_def.get("health_impact", {}).items():
                    health_delta[k] = health_delta.get(k, 0) + v

        if not new_events and step > 1:
            fallback_candidates = [d for d in CHAOS_CATALOG if d["severity"] == "medium"]
            fallback_def = random.choice(fallback_candidates or CHAOS_CATALOG)
            target = random.choice(fallback_def["targets"])
            now = time.time()
            event_id = f"chaos-{uuid.uuid4().hex[:8]}"
            event = ChaosEvent(
                id=event_id,
                type=fallback_def["type"],
                description=fallback_def["description"].format(target=target),
                triggered_at=now,
                impact=fallback_def["impact"].format(target=target),
                severity=fallback_def["severity"],
            )
            new_events.append(event)
            self.chaos_history.append(event)
            new_alerts.append(Alert(
                id=f"alert-{uuid.uuid4().hex[:8]}",
                severity=fallback_def["severity"],
                message=f"[CHAOS] {event.description}",
                service=target,
                timestamp=now,
            ))
            if fallback_def["severity"] in ("critical", "high"):
                new_incidents.append(Incident(
                    id=f"inc-{uuid.uuid4().hex[:8]}",
                    type=fallback_def["type"],
                    severity=fallback_def["severity"],
                    description=event.impact,
                    affected_services=[target],
                    started_at=now,
                ))
            for k, v in fallback_def.get("health_impact", {}).items():
                health_delta[k] = health_delta.get(k, 0) + v

        if not new_events and step > 1:
            fallback_def = random.choice([d for d in CHAOS_CATALOG if d["severity"] in ("medium", "high")])
            target = random.choice(fallback_def["targets"])
            now = time.time()
            event_id = f"chaos-{uuid.uuid4().hex[:8]}"
            event = ChaosEvent(
                id=event_id,
                type=fallback_def["type"],
                description=fallback_def["description"].format(target=target),
                triggered_at=now,
                impact=fallback_def["impact"].format(target=target),
                severity=fallback_def["severity"],
            )
            new_events.append(event)
            self.chaos_history.append(event)
            new_alerts.append(Alert(
                id=f"alert-{uuid.uuid4().hex[:8]}",
                severity=fallback_def["severity"],
                message=f"[CHAOS] {event.description}",
                service=target,
                timestamp=now,
            ))
            if fallback_def["severity"] in ("critical", "high"):
                new_incidents.append(Incident(
                    id=f"inc-{uuid.uuid4().hex[:8]}",
                    type=fallback_def["type"],
                    severity=fallback_def["severity"],
                    description=event.impact,
                    affected_services=[target],
                    started_at=now,
                ))
            for k, v in fallback_def.get("health_impact", {}).items():
                health_delta[k] = health_delta.get(k, 0) + v

        return new_events, new_alerts, new_incidents, health_delta

    def adapt_to_performance(self, reward: float, health_score: float) -> None:
        if reward >= 0.65 and health_score >= 0.6:
            self.difficulty_multiplier = min(3.0, self.difficulty_multiplier + 0.08)
        else:
            self.difficulty_multiplier = max(self.base_multiplier, self.difficulty_multiplier - 0.03)

    def generate_realistic_log(self, service: str, severity: str = "ERROR") -> LogEntry:
        templates = {
            "ERROR": [
                f"Connection pool exhausted for {service}",
                f"Unhandled exception in {service}: NullPointerException at line 847",
                f"Timeout after 30000ms waiting for {service}",
                f"Circuit breaker OPEN for {service} — failing fast",
                f"Health check FAILED for {service} (attempt 3/3)",
            ],
            "WARN": [
                f"High memory utilization (87%) on {service}",
                f"Slow query detected on {service}: 4.2s (threshold: 1s)",
                f"Rate limit approaching for {service}: 9847/10000 req/min",
                f"Retry attempt 2/3 for {service}",
                f"Disk usage at 82% on {service}",
            ],
            "INFO": [
                f"Deployment completed successfully for {service} v2.4.1",
                f"Auto-scaling triggered: {service} scaled to 8 replicas",
                f"Health check OK for {service}",
                f"Cache warm-up complete for {service}",
                f"Backup completed for {service}: 14.2GB",
            ],
        }
        msg = random.choice(templates.get(severity, templates["INFO"]))
        return LogEntry(
            timestamp=time.time(),
            level=severity,
            service=service,
            message=msg,
            metadata={"trace_id": uuid.uuid4().hex[:16], "region": random.choice(["us-east-1", "eu-west-2"])},
        )

    def get_history(self) -> List[ChaosEvent]:
        return self.chaos_history
