import time
import logging
import random
from typing import Tuple, Dict, Any, Optional, List
from copy import deepcopy

from env.models import (
    Observation, Action, ActionType, RiskLevel,
    SystemHealth, Alert, Incident, RewardBreakdown,
    Service, ServiceStatus, BusinessMetrics, TimelineEvent,
    EnterpriseMetrics, Team, PostIncidentReview
)
from env.tasks import get_task, build_initial_observation
from env.chaos_engine import ChaosEngine
from env.grader import Grader

logger = logging.getLogger("ACEA")


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


class ACEAEnvironment:
    """
    Autonomous Enterprise ChaosOps Arena — OpenEnv-compatible environment.
    """

    def __init__(self, difficulty: str = "medium"):
        self.difficulty = difficulty
        self._task: Dict[str, Any] = {}
        self._observation: Optional[Observation] = None
        self._chaos_engine: Optional[ChaosEngine] = None
        self._grader: Optional[Grader] = None
        self._step_count: int = 0
        self._start_time: float = 0.0
        self._done: bool = False
        self._episode_reward: float = 0.0
        self._all_chaos_events = []
        self._action_log = []
        self._reward_log = []
        self._services: List[Service] = []
        self._incident_root_causes: Dict[str, str] = {}
        self._business_metrics: BusinessMetrics = BusinessMetrics()
        self._timeline: List[TimelineEvent] = []
        self._service_dependencies: Dict[str, List[str]] = {}
        self._postmortem_reviews: List[PostIncidentReview] = []
        self._enterprise_metrics: Optional[EnterpriseMetrics] = None
        self._teams: List[Team] = []

    # ─────────────────────────────────────────────────────────────────
    # OpenEnv API
    # ─────────────────────────────────────────────────────────────────

    def reset(self) -> Observation:
        """Reset environment to initial state. [START]"""
        logger.info("[START] Resetting ACEA environment — difficulty=%s", self.difficulty)

        self._task = get_task(self.difficulty)
        self._observation = build_initial_observation(self._task)
        self._chaos_engine = ChaosEngine(difficulty=self._task["initial_state"]["chaos_difficulty"])
        self._grader = Grader(self._task)
        self._step_count = 0
        self._start_time = time.time()
        self._done = False
        self._episode_reward = 0.0
        self._all_chaos_events = []
        self._action_log = []
        self._reward_log = []
        self._services = self._task["initial_state"].get("services", [])
        self._incident_root_causes = self._task.get("incident_root_causes", {})
        self._business_metrics = BusinessMetrics()
        self._timeline = [TimelineEvent(
            timestamp=self._start_time,
            type="episode_start",
            description="Episode initialized",
            details={
                "difficulty": self.difficulty,
                "root_causes": list(self._incident_root_causes.values()),
            },
        )]
        self._service_dependencies = {svc.name: svc.dependencies for svc in self._services}

        # Enterprise metrics initialization
        sla_targets = self._task.get("sla_targets", {})
        self._enterprise_metrics = EnterpriseMetrics(
            mttr_target=sla_targets.get("mttr_target", 15.0),
            sla_uptime_target=sla_targets.get("uptime_pct", 99.9),
            compliance_violations=0,
            compliance_risk_score=0.0,
            regulatory_exposure=self._task.get("regulatory_exposure", ""),
            customer_impact_tier=self._task.get("customer_impact_tier", "low"),
            estimated_customers_affected=self._task.get("estimated_affected_customers", 0),
        )
        self._postmortem_reviews = []

        # Initialize teams based on task requirements
        self._teams = []
        team_specs = {
            "sre": Team(name="SRE Team", specialty="infrastructure", available=True, response_time_minutes=5, expertise_match=0.9),
            "backend": Team(name="Backend Team", specialty="application", available=True, response_time_minutes=8, expertise_match=0.8),
            "database": Team(name="Database Team", specialty="database", available=True, response_time_minutes=10, expertise_match=0.85),
            "security": Team(name="Security Team", specialty="security", available=False, response_time_minutes=20, expertise_match=0.95),
            "ciso": Team(name="CISO Office", specialty="compliance", available=False, response_time_minutes=30, expertise_match=1.0),
            "legal": Team(name="Legal Team", specialty="legal", available=False, response_time_minutes=35, expertise_match=0.9),
        }
        for team_name in self._task.get("required_teams", ["sre", "backend"]):
            if team_name in team_specs:
                self._teams.append(team_specs[team_name])

        self._observation.enterprise_metrics = self._enterprise_metrics.model_dump()
        self._observation.teams = self._teams
        self._observation.reviews = []

        logger.info("[START] Task: %s | Max steps: %d | Enterprise: %s", self._task["name"], self._task["max_steps"], self._enterprise_metrics.compliance_risk_score)
        return self._observation

    def step(self, action: Action) -> Tuple[Observation, float, bool, Dict[str, Any]]:
        """Execute one action step. [STEP]"""
        if self._done:
            raise RuntimeError("Environment is done. Call reset() first.")
        if self._observation is None:
            raise RuntimeError("Call reset() before step().")

        self._step_count += 1
        logger.info(
            "[STEP] Step=%d | Action=%s | Target=%s | Priority=%d | Reasoning='%s'",
            self._step_count,
            action.type.value,
            action.target,
            action.priority,
            action.reasoning[:80],
        )

        # 1. Predict action impact and apply effects to system health
        predicted_impact = self._predict_action_impact(action)
        pre_step_health = self._observation.system_health
        health = self._apply_action(action, pre_step_health)

        # 2. Run chaos engine
        chaos_events, new_alerts, new_incidents, health_delta = self._chaos_engine.tick(self._step_count)
        self._all_chaos_events.extend(chaos_events)

        # Apply chaos health impact
        health = self._apply_health_delta(health, health_delta)

        # 3. Generate new log entries
        new_logs = [
            self._chaos_engine.generate_realistic_log(
                random.choice(["api-gateway", "app-server-01", "postgres-primary"]),
                random.choice(["ERROR", "WARN", "INFO"]),
            )
            for _ in range(random.randint(1, 3))
        ]

        # 4. Resolve incidents based on action
        resolved_incidents, remaining_incidents = self._resolve_incidents(
            action, self._observation.active_incidents + new_incidents
        )

        # 5. Update alerts
        remaining_alerts = [a for a in self._observation.alerts if not a.resolved]
        remaining_alerts.extend(new_alerts)

        # 6. Apply service-level effects and propagate dependency failures
        self._update_service_statuses(new_incidents + resolved_incidents, remaining_incidents)
        health = self._synchronize_service_health(health)
        business_impact = self._update_business_metrics(health, remaining_incidents)
        self._update_team_status(action, remaining_incidents)
        enterprise_impact = self._update_enterprise_metrics(health, remaining_incidents, resolved_incidents)
        actual_impact = self._measure_actual_impact(pre_step_health, health)

        # 7. Compute reward
        system_health_score = self._compute_health_score(health)
        incident_types = [inc.type for inc in remaining_incidents]
        root_cause_hit = self._root_cause_resolved(action, resolved_incidents)
        
        # Compute enterprise reward parameters
        customer_impact_count = sum(inc.customer_impact_count for inc in remaining_incidents)
        compliance_risk = self._enterprise_metrics.compliance_risk_score if self._enterprise_metrics else 0.0
        incident_cost_baseline = self._task.get("incident_cost_baseline", 1000.0)
        sla_breach_likelihood = 0.0 if self._step_count < 5 else min(1.0, (self._step_count - 5) / 20.0)
        
        reward_breakdown = self._grader.score_action(
            action,
            incident_types,
            system_health_score,
            self._step_count,
            self._task["max_steps"],
            root_cause_hit=root_cause_hit,
            business_loss=business_impact.revenue_loss,
            collapse_score=business_impact.collapse_score,
            # Enterprise parameters
            sla_breach_likelihood=sla_breach_likelihood,
            customer_impact_count=customer_impact_count,
            compliance_risk=compliance_risk,
            incident_cost_per_minute=incident_cost_baseline,
        )
        reward = reward_breakdown.total
        self._episode_reward += reward
        self._reward_log.append(reward)

        # 7. Adjust chaos intensity based on recent performance
        self._adapt_chaos_intensity(reward, system_health_score)

        # 8. Determine risk level
        risk_level = self._compute_risk_level(remaining_incidents, health)

        # 8. Check done condition
        max_steps = self._task["max_steps"]
        done = (
            self._step_count >= max_steps
            or len(remaining_incidents) == 0
            or health.uptime_pct < 20.0
        )
        self._done = done

        # 9. Build new observation
        new_observation = Observation(
            alerts=remaining_alerts[-20:],  # keep latest 20
            logs=(self._observation.logs + new_logs)[-30:],
            tickets=self._observation.tickets,
            system_health=health,
            active_incidents=remaining_incidents,
            risk_level=risk_level,
            time_elapsed=int(time.time() - self._start_time),
            chaos_events=chaos_events,
            step_count=self._step_count,
            services=self._services,
            timeline=self._timeline,
            enterprise_metrics=self._enterprise_metrics.model_dump() if self._enterprise_metrics else {},
            teams=self._teams,
            reviews=self._postmortem_reviews,
        )
        self._observation = new_observation

        # 10. Counterfactual analysis
        counterfactual = self._grader.counterfactual_analysis(action, incident_types)

        # 11. Info dict
        info = {
            "step": self._step_count,
            "task": self._task["name"],
            "difficulty": self.difficulty,
            "reward_breakdown": reward_breakdown.model_dump(),
            "resolved_incidents": [inc.id for inc in resolved_incidents],
            "chaos_events_this_step": [e.model_dump() for e in chaos_events],
            "predicted_impact": predicted_impact,
            "actual_impact": actual_impact,
            "business_metrics": business_impact.model_dump(),
            "counterfactual": counterfactual,
            "trajectory_score": self._grader.compute_trajectory_score(),
            "episode_reward_so_far": round(self._episode_reward, 4),
            "system_health_score": round(system_health_score, 4),
            "done_reason": self._done_reason(remaining_incidents, health) if done else None,
        }

        action_entry = {
            "step": self._step_count,
            "action": action.model_dump(),
            "reward": reward,
            "reward_breakdown": reward_breakdown.model_dump(),
        }
        self._action_log.append(action_entry)
        self._append_timeline_event(
            "step_completed",
            f"Step {self._step_count} completed",
            {
                "action": action.model_dump(),
                "reward": reward,
                "root_cause_hit": root_cause_hit,
                "predicted_impact": predicted_impact,
                "actual_impact": actual_impact,
            },
        )

        if done:
            summary = self._grader.get_summary()
            info["episode_summary"] = summary
            review = self._generate_postmortem_review(resolved_incidents, remaining_incidents, action, reward_breakdown)
            if review:
                self._postmortem_reviews.append(review)
                new_observation.reviews = self._postmortem_reviews
            logger.info(
                "[END] Episode complete | Steps=%d | TotalReward=%.4f | TrajectoryScore=%.4f",
                self._step_count,
                self._episode_reward,
                summary["trajectory_score"],
            )

        return new_observation, reward, done, info

    def state(self) -> Dict[str, Any]:
        """Return full internal environment state."""
        if self._observation is None:
            return {"status": "not_initialized", "message": "Call reset() first."}
        return {
            "status": "running" if not self._done else "done",
            "difficulty": self.difficulty,
            "task_name": self._task.get("name", ""),
            "step_count": self._step_count,
            "max_steps": self._task.get("max_steps", 20),
            "episode_reward": round(self._episode_reward, 4),
            "trajectory_score": self._grader.compute_trajectory_score() if self._grader else 0.0,
            "observation": self._observation.model_dump(),
            "enterprise_metrics": self._enterprise_metrics.model_dump() if self._enterprise_metrics else {},
            "teams": [team.model_dump() for team in self._teams],
            "reviews": [review.model_dump() for review in self._postmortem_reviews],
            "business_metrics": self._business_metrics.model_dump(),
            "chaos_history": [e.model_dump() for e in self._all_chaos_events],
            "action_log": self._action_log,
            "reward_log": self._reward_log,
            "time_elapsed": int(time.time() - self._start_time) if self._start_time else 0,
        }

    # ─────────────────────────────────────────────────────────────────
    # Internal helpers
    # ─────────────────────────────────────────────────────────────────

    def _append_timeline_event(self, event_type: str, description: str, details: Dict[str, Any]) -> None:
        self._timeline.append(TimelineEvent(timestamp=time.time(), type=event_type, description=description, details=details))

    def _predict_action_impact(self, action: Action) -> Dict[str, float]:
        impact = {
            "latency_delta": 0.0,
            "cost_delta": 0.0,
            "stability_delta": 0.0,
            "business_impact": 0.0,
        }
        if action.type == ActionType.RESTART_SERVICE:
            impact = {"latency_delta": -800.0, "cost_delta": 0.08, "stability_delta": 0.15, "business_impact": -0.04}
        elif action.type == ActionType.SCALE_SYSTEM:
            impact = {"latency_delta": -1200.0, "cost_delta": 0.18, "stability_delta": 0.12, "business_impact": -0.08}
        elif action.type == ActionType.DEBUG_ISSUE:
            impact = {"latency_delta": -200.0, "cost_delta": 0.02, "stability_delta": 0.10, "business_impact": -0.02}
        elif action.type == ActionType.ISOLATE_SYSTEM:
            impact = {"latency_delta": 400.0, "cost_delta": 0.09, "stability_delta": 0.20, "business_impact": -0.03}
        elif action.type == ActionType.NOTIFY_USER:
            impact = {"latency_delta": 0.0, "cost_delta": 0.01, "stability_delta": 0.05, "business_impact": 0.0}
        elif action.type == ActionType.IGNORE:
            impact = {"latency_delta": 200.0, "cost_delta": 0.0, "stability_delta": -0.15, "business_impact": 0.10}
        return {k: round(v, 4) for k, v in impact.items()}

    def _measure_actual_impact(self, before: SystemHealth, after: SystemHealth) -> Dict[str, float]:
        return {
            "latency_delta": round(after.latency_ms - before.latency_ms, 4),
            "uptime_delta": round(after.uptime_pct - before.uptime_pct, 4),
            "error_rate_delta": round(after.error_rate - before.error_rate, 4),
            "stability_delta": round(self._compute_health_score(after) - self._compute_health_score(before), 4),
        }

    def _root_cause_resolved(self, action: Action, resolved_incidents: list) -> bool:
        for inc in resolved_incidents:
            root_service = self._incident_root_causes.get(inc.id)
            if root_service and root_service.lower() in action.target.lower():
                return True
        return False

    def _update_service_statuses(self, new_incidents: list, remaining_incidents: list) -> None:
        service_map = {svc.name: svc for svc in self._services}
        for inc in new_incidents + remaining_incidents:
            for service_name in inc.affected_services:
                svc = service_map.get(service_name)
                if not svc:
                    continue
                if inc.severity == "critical":
                    svc.status = ServiceStatus.DOWN
                    svc.latency_ms += 2200.0
                    svc.load_pct = min(100.0, svc.load_pct + 20.0)
                elif inc.severity == "high":
                    svc.status = ServiceStatus.DEGRADED
                    svc.latency_ms += 1100.0
                    svc.load_pct = min(100.0, svc.load_pct + 15.0)
                elif inc.severity == "medium":
                    svc.status = ServiceStatus.DEGRADED
                    svc.latency_ms += 650.0
                    svc.load_pct = min(100.0, svc.load_pct + 10.0)
                else:
                    svc.latency_ms += 200.0
                    svc.load_pct = min(100.0, svc.load_pct + 5.0)

        for svc in self._services:
            if svc.status == ServiceStatus.HEALTHY:
                for dependency in svc.dependencies:
                    dep = service_map.get(dependency)
                    if dep and dep.status == ServiceStatus.DOWN:
                        svc.status = ServiceStatus.DEGRADED
                        svc.latency_ms += 900.0
                        svc.load_pct = min(100.0, svc.load_pct + 12.0)
                    elif dep and dep.status == ServiceStatus.DEGRADED:
                        svc.latency_ms += 450.0
                        svc.load_pct = min(100.0, svc.load_pct + 8.0)

        for svc in self._services:
            if svc.load_pct >= 95.0 and svc.status == ServiceStatus.HEALTHY:
                svc.status = ServiceStatus.DEGRADED
            svc.latency_ms = max(10.0, svc.latency_ms)
            svc.load_pct = min(100.0, max(0.0, svc.load_pct))

    def _synchronize_service_health(self, health: SystemHealth) -> SystemHealth:
        if not self._services:
            return health

        max_latency = max((svc.latency_ms for svc in self._services), default=health.latency_ms)
        down_count = sum(1 for svc in self._services if svc.status == ServiceStatus.DOWN)
        degraded_count = sum(1 for svc in self._services if svc.status == ServiceStatus.DEGRADED)

        health.latency_ms = max(health.latency_ms, max_latency)
        health.error_rate = _clamp(health.error_rate + down_count * 14.0 + degraded_count * 7.0, 0.0, 100.0)
        health.uptime_pct = _clamp(health.uptime_pct - down_count * 12.0 - degraded_count * 5.0, 0.0, 100.0)
        health.active_nodes = max(1, min(health.total_nodes, health.active_nodes - down_count))
        return health

    def _update_business_metrics(self, health: SystemHealth, remaining_incidents: list) -> BusinessMetrics:
        down_count = sum(1 for svc in self._services if svc.status == ServiceStatus.DOWN)
        degraded_count = sum(1 for svc in self._services if svc.status == ServiceStatus.DEGRADED)
        loss = (1.0 - self._compute_health_score(health)) * 2200.0 + len(remaining_incidents) * 520.0
        self._business_metrics.revenue_loss += round(max(0.0, loss), 2)
        if health.latency_ms > 1200.0 or down_count >= 1:
            self._business_metrics.sla_violations += 1
        satisfaction_drop = min(0.2, 0.04 * max(1, len(remaining_incidents)) + 0.06 * down_count)
        self._business_metrics.customer_satisfaction = _clamp(self._business_metrics.customer_satisfaction - satisfaction_drop, 0.0, 1.0)
        collapse_score = max(0.0, 1.0 - (down_count * 0.22 + degraded_count * 0.08))
        self._business_metrics.collapse_score = round(collapse_score, 4)
        self._business_metrics.system_stability = round(self._compute_health_score(health) * 0.75 + collapse_score * 0.25, 4)
        return self._business_metrics

    def _update_team_status(self, action: Action, remaining_incidents: list) -> None:
        fatigue_increase = 0.02 if action.type in [ActionType.DEBUG_ISSUE, ActionType.ISOLATE_SYSTEM] else 0.01
        incident_count = len(remaining_incidents)
        for team in self._teams:
            if any(inc.type in ["security_breach", "ddos_attack"] for inc in remaining_incidents) and team.specialty == "security":
                team.available = True
                team.fatigue_level = _clamp(team.fatigue_level + 0.04 + incident_count * 0.01, 0.0, 1.0)
            elif any(inc.type in ["database_outage", "database_degradation"] for inc in remaining_incidents) and team.specialty == "database":
                team.available = True
                team.fatigue_level = _clamp(team.fatigue_level + 0.03 + incident_count * 0.01, 0.0, 1.0)
            else:
                team.fatigue_level = _clamp(team.fatigue_level + fatigue_increase + (incident_count * 0.005), 0.0, 1.0)
            if team.fatigue_level > 0.8:
                team.available = False

    def _update_enterprise_metrics(self, health: SystemHealth, remaining_incidents: list, resolved_incidents: list) -> EnterpriseMetrics:
        if not self._enterprise_metrics:
            return EnterpriseMetrics()
        # MTTR approximation based on step count and incident count
        self._enterprise_metrics.mttr_actual = round(min(self._enterprise_metrics.mttr_target * 2, self._step_count * 1.8 + len(resolved_incidents) * 0.5), 2)
        self._enterprise_metrics.sla_uptime_actual = _clamp(self._enterprise_metrics.sla_uptime_actual - max(0.0, (self._compute_health_score(health) - 0.65) * 5.0), 0.0, 100.0)
        if len(remaining_incidents) > 0 and health.uptime_pct < 95.0:
            self._enterprise_metrics.sla_violation_count += 1
            self._enterprise_metrics.sla_violation_revenue_impact += max(200.0, (100.0 - health.uptime_pct) * 18.0)
        self._enterprise_metrics.incident_response_cost += round(250.0 + len(remaining_incidents) * 80.0 + (1.0 - health.uptime_pct / 100.0) * 320.0, 2)
        self._enterprise_metrics.infrastructure_cost += round(120.0 + len(self._services) * 18.0, 2)
        self._enterprise_metrics.total_cost_of_incident = round(
            self._enterprise_metrics.incident_response_cost + self._enterprise_metrics.infrastructure_cost + self._business_metrics.revenue_loss * 0.03,
            2,
        )
        self._enterprise_metrics.team_fatigue_score = round(
            sum(team.fatigue_level for team in self._teams) / max(len(self._teams), 1),
            4,
        )
        self._enterprise_metrics.alert_fatigue_count = max(0, self._enterprise_metrics.alert_fatigue_count + len([inc for inc in remaining_incidents if inc.severity in ["low", "medium"]]))
        return self._enterprise_metrics

    def _generate_postmortem_review(self, resolved_incidents: list, remaining_incidents: list, action: Action, reward_breakdown: RewardBreakdown) -> Optional[PostIncidentReview]:
        if self._enterprise_metrics is None:
            return None
        if not resolved_incidents and not remaining_incidents:
            return None
        incident_id = resolved_incidents[-1].id if resolved_incidents else (remaining_incidents[-1].id if remaining_incidents else "unknown")
        summary = (
            f"Step {self._step_count}: {action.type.value} targeted {action.target}. "
            f"Remaining incidents: {len(remaining_incidents)}."
        )
        lessons = [
            "Validate root cause before changing topology.",
            "Escalate security incidents immediately to reduce regulatory exposure.",
            "Balance scale and restart actions to avoid unnecessary cost.",
        ]
        recommendations = [
            "Document incident timeline and customer impact in the postmortem.",
            "Improve alert thresholds for dependent services.",
            "Refresh team rotations when fatigue exceeds 0.8.",
        ]
        if reward_breakdown.total < 0.3:
            lessons.append("Review why the action was suboptimal and improve incident detection.")
            recommendations.append("Run a tabletop exercise for similar failure domains.")
        if self._enterprise_metrics.compliance_risk_score > 0.5:
            lessons.append("Compliance risk remains high; investigate regulatory controls.")
            recommendations.append("Engage the CISO team for compliance remediation.")
        return PostIncidentReview(
            id=f"review-{int(time.time()*1000)}",
            incident_id=incident_id,
            summary=summary,
            lessons_learned=lessons,
            recommendations=recommendations,
            created_at=time.time(),
        )

    def _adapt_chaos_intensity(self, reward: float, health_score: float) -> None:
        if self._chaos_engine:
            self._chaos_engine.adapt_to_performance(reward, health_score)

    def _apply_action(self, action: Action, health: SystemHealth) -> SystemHealth:
        """Modify system health based on action type."""
        h = health.model_dump()

        if action.type == ActionType.RESTART_SERVICE:
            h["cpu_usage"] = _clamp(h["cpu_usage"] - 20, 0, 100)
            h["error_rate"] = _clamp(h["error_rate"] - 25, 0, 100)
            h["latency_ms"] = _clamp(h["latency_ms"] * 0.6, 10, 99999)
            h["uptime_pct"] = _clamp(h["uptime_pct"] + 5, 0, 100)

        elif action.type == ActionType.SCALE_SYSTEM:
            if h["active_nodes"] < h["total_nodes"]:
                h["active_nodes"] = min(h["active_nodes"] + 2, h["total_nodes"])
            h["cpu_usage"] = _clamp(h["cpu_usage"] - 15, 0, 100)
            h["latency_ms"] = _clamp(h["latency_ms"] * 0.75, 10, 99999)

        elif action.type == ActionType.DEBUG_ISSUE:
            h["error_rate"] = _clamp(h["error_rate"] - 10, 0, 100)
            h["memory_usage"] = _clamp(h["memory_usage"] - 5, 0, 100)

        elif action.type == ActionType.ISOLATE_SYSTEM:
            h["error_rate"] = _clamp(h["error_rate"] - 30, 0, 100)
            h["cpu_usage"] = _clamp(h["cpu_usage"] - 10, 0, 100)
            h["uptime_pct"] = _clamp(h["uptime_pct"] - 3, 0, 100)  # small cost of isolation

        elif action.type == ActionType.NOTIFY_USER:
            # No direct health impact but logged
            pass

        elif action.type == ActionType.IGNORE:
            # Health degrades slightly when ignored
            h["error_rate"] = _clamp(h["error_rate"] + 5, 0, 100)
            h["uptime_pct"] = _clamp(h["uptime_pct"] - 2, 0, 100)

        return SystemHealth(**h)

    def _apply_health_delta(self, health: SystemHealth, delta: dict) -> SystemHealth:
        h = health.model_dump()
        for k, v in delta.items():
            if k in h:
                if k == "uptime_pct":
                    h[k] = _clamp(h[k] + v, 0, 100)
                elif k == "latency_ms":
                    h[k] = max(10.0, h[k] + v)
                else:
                    h[k] = _clamp(h[k] + v, 0, 100)
        return SystemHealth(**h)

    def _resolve_incidents(self, action: Action, incidents: list):
        """Determine which incidents are resolved by this action."""
        resolved = []
        remaining = []
        resolution_map = {
            ActionType.RESTART_SERVICE: ["server_crash", "service_degradation", "memory_leak"],
            ActionType.SCALE_SYSTEM: ["traffic_spike"],
            ActionType.ISOLATE_SYSTEM: ["security_breach", "ddos_attack", "network_partition"],
            ActionType.DEBUG_ISSUE: ["database_outage", "database_degradation", "cert_expiry"],
            ActionType.NOTIFY_USER: ["executive_escalation", "customer_escalation"],
        }
        severity_bonus = {"critical": 0.85, "high": 0.7, "medium": 0.55, "low": 0.35}
        resolvable = resolution_map.get(action.type, [])
        for inc in incidents:
            base_chance = 0.15
            if inc.type in resolvable:
                base_chance = 0.55
            priority_bonus = (action.priority - 1) * 0.1
            severity_factor = severity_bonus.get(inc.severity.lower(), 0.35)
            chance = min(0.95, max(0.05, base_chance + priority_bonus * severity_factor))
            if not inc.resolved and random.random() < chance:
                inc_copy = inc.model_copy()
                inc_copy.resolved = True
                inc_copy.resolution_time = time.time()
                resolved.append(inc_copy)
            else:
                remaining.append(inc)
        return resolved, remaining

    def _compute_health_score(self, health: SystemHealth) -> float:
        """Compute a 0–1 health score."""
        cpu_score = 1.0 - (health.cpu_usage / 100.0)
        error_score = 1.0 - (health.error_rate / 100.0)
        latency_score = max(0.0, 1.0 - (health.latency_ms / 10000.0))
        uptime_score = health.uptime_pct / 100.0
        node_score = health.active_nodes / health.total_nodes
        return round(
            0.25 * cpu_score
            + 0.25 * error_score
            + 0.20 * latency_score
            + 0.20 * uptime_score
            + 0.10 * node_score,
            4,
        )

    def _compute_risk_level(self, incidents: list, health: SystemHealth) -> RiskLevel:
        critical_count = sum(1 for i in incidents if i.severity == "critical")
        high_count = sum(1 for i in incidents if i.severity == "high")
        if critical_count >= 2 or health.uptime_pct < 70:
            return RiskLevel.CRITICAL
        if critical_count >= 1 or high_count >= 2:
            return RiskLevel.HIGH
        if high_count >= 1 or health.error_rate > 20:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW

    def _done_reason(self, remaining_incidents: list, health: SystemHealth) -> str:
        if len(remaining_incidents) == 0:
            return "All incidents resolved"
        if health.uptime_pct < 20.0:
            return "System critically degraded — uptime below 20%"
        return f"Max steps ({self._task['max_steps']}) reached"
