from typing import List, Dict, Any
from env.models import Action, ActionType, RewardBreakdown


OPTIMAL_ACTION_WEIGHTS = {
    "security_breach": {
        ActionType.ISOLATE_SYSTEM: 1.0,
        ActionType.NOTIFY_USER: 0.6,
        ActionType.DEBUG_ISSUE: 0.4,
        ActionType.RESTART_SERVICE: 0.1,
        ActionType.SCALE_SYSTEM: -0.2,
        ActionType.IGNORE: -1.0,
    },
    "server_crash": {
        ActionType.RESTART_SERVICE: 1.0,
        ActionType.SCALE_SYSTEM: 0.7,
        ActionType.DEBUG_ISSUE: 0.5,
        ActionType.ISOLATE_SYSTEM: 0.2,
        ActionType.NOTIFY_USER: 0.3,
        ActionType.IGNORE: -1.0,
    },
    "database_outage": {
        ActionType.DEBUG_ISSUE: 0.9,
        ActionType.RESTART_SERVICE: 0.8,
        ActionType.SCALE_SYSTEM: 0.4,
        ActionType.ISOLATE_SYSTEM: 0.3,
        ActionType.NOTIFY_USER: 0.5,
        ActionType.IGNORE: -0.8,
    },
    "traffic_spike": {
        ActionType.SCALE_SYSTEM: 1.0,
        ActionType.ISOLATE_SYSTEM: 0.3,
        ActionType.DEBUG_ISSUE: 0.4,
        ActionType.NOTIFY_USER: 0.2,
        ActionType.RESTART_SERVICE: 0.1,
        ActionType.IGNORE: -0.5,
    },
    "service_degradation": {
        ActionType.DEBUG_ISSUE: 0.8,
        ActionType.RESTART_SERVICE: 0.9,
        ActionType.SCALE_SYSTEM: 0.5,
        ActionType.NOTIFY_USER: 0.4,
        ActionType.ISOLATE_SYSTEM: 0.1,
        ActionType.IGNORE: -0.7,
    },
    "ddos_attack": {
        ActionType.ISOLATE_SYSTEM: 0.9,
        ActionType.SCALE_SYSTEM: 0.6,
        ActionType.DEBUG_ISSUE: 0.4,
        ActionType.NOTIFY_USER: 0.3,
        ActionType.RESTART_SERVICE: 0.2,
        ActionType.IGNORE: -1.0,
    },
    "memory_leak": {
        ActionType.RESTART_SERVICE: 1.0,
        ActionType.DEBUG_ISSUE: 0.8,
        ActionType.SCALE_SYSTEM: 0.3,
        ActionType.NOTIFY_USER: 0.2,
        ActionType.ISOLATE_SYSTEM: 0.1,
        ActionType.IGNORE: -0.8,
    },
    "default": {
        ActionType.DEBUG_ISSUE: 0.6,
        ActionType.RESTART_SERVICE: 0.5,
        ActionType.SCALE_SYSTEM: 0.4,
        ActionType.NOTIFY_USER: 0.3,
        ActionType.ISOLATE_SYSTEM: 0.2,
        ActionType.IGNORE: -0.5,
    },
}


class Grader:
    """Trajectory-based grader that scores 0.0–1.0."""

    def __init__(self, task: Dict[str, Any]):
        self.task = task
        self.action_history: List[Action] = []
        self.reward_history: List[float] = []
        self.optimal_sequence = task.get("optimal_actions", [])

    def score_action(
        self,
        action: Action,
        active_incident_types: List[str],
        system_health_score: float,
        step: int,
        max_steps: int,
        root_cause_hit: bool = False,
        business_loss: float = 0.0,
        collapse_score: float = 1.0,
        # Enterprise parameters
        sla_breach_likelihood: float = 0.0,
        customer_impact_count: int = 0,
        compliance_risk: float = 0.0,
        incident_cost_per_minute: float = 1000.0,
    ) -> RewardBreakdown:
        """Score a single action and return detailed breakdown."""

        # 1. Incident resolution accuracy
        best_weight = 0.0
        for inc_type in active_incident_types:
            weights = OPTIMAL_ACTION_WEIGHTS.get(inc_type, OPTIMAL_ACTION_WEIGHTS["default"])
            w = weights.get(action.type, 0.0)
            best_weight = max(best_weight, w)
        incident_resolution = max(0.0, min(1.0, best_weight))

        # 2. Prioritization accuracy
        expected_priority = self._expected_priority(active_incident_types)
        priority_diff = abs(action.priority - expected_priority)
        prioritization_accuracy = max(0.0, 1.0 - (priority_diff / 3.0))

        # 3. Speed bonus (earlier is better)
        speed_bonus = max(0.0, 1.0 - (step / max_steps)) * 0.3

        # 4. System stability contribution
        system_stability = system_health_score

        # 5. Customer satisfaction (notify_user when tickets are escalated)
        customer_satisfaction = 0.3
        if action.type == ActionType.NOTIFY_USER and len(active_incident_types) > 0:
            customer_satisfaction = 0.8

        # 6. Root-cause resolution bonus
        causality_bonus = 0.3 if root_cause_hit else 0.0

        # 7. Confidence penalty for low-certainty actions
        confidence_penalty = 0.0
        if action.confidence < 0.5 and incident_resolution < 0.5:
            confidence_penalty = round((0.5 - action.confidence) * 0.25, 4)

        # 8. Business and collapse penalties
        business_penalty = min(0.20, business_loss / 20000.0)
        collapse_penalty = max(0.0, 0.12 - max(0.0, collapse_score - 0.7) * 0.05)

        # 9. Cost penalty (over-scaling or unnecessary restarts)
        cost_penalty = 0.0
        if action.type == ActionType.SCALE_SYSTEM and system_health_score > 0.7:
            cost_penalty = 0.1

        # 10. Security penalty (ignoring security incidents)
        security_penalty = 0.0
        if "security_breach" in active_incident_types and action.type == ActionType.IGNORE:
            security_penalty = 0.5
        elif "ddos_attack" in active_incident_types and action.type == ActionType.IGNORE:
            security_penalty = 0.4

        # 11-16. Enterprise components
        # SLA achievement (faster action = higher score)
        sla_achievement = max(0.0, 1.0 - sla_breach_likelihood * 2.0)

        # Team coordination (quality of targeting based on customer impact)
        team_coordination = 0.5 if customer_impact_count > 100 and action.type != ActionType.IGNORE else 0.1

        # Escalation appropriateness (escalate when needed for critical/security incidents)
        escalation_appropriateness = 0.0
        if "security_breach" in active_incident_types or "ddos_attack" in active_incident_types:
            escalation_appropriateness = 0.6 if action.priority >= Priority.HIGH else 0.1
        elif any(t in active_incident_types for t in ["database_outage", "server_crash"]):
            escalation_appropriateness = 0.4 if action.priority >= Priority.HIGH else 0.2

        # Compliance risk reduction
        compliance_risk_reduction = max(0.0, compliance_risk * 0.8) if not action.type == ActionType.IGNORE else 0.0

        # Cost efficiency (be thoughtful with expensive actions)
        incident_cost_this_minute = incident_cost_per_minute * (1.0 if action.type == ActionType.SCALE_SYSTEM else 0.5)
        cost_efficiency = 0.5 if action.type != ActionType.SCALE_SYSTEM else 0.2

        # Customer impact mitigation (notify users or reduce impact)
        customer_impact_mitigation = 0.0
        if action.type == ActionType.NOTIFY_USER and customer_impact_count > 50:
            customer_impact_mitigation = 0.5
        elif action.type == ActionType.ISOLATE_SYSTEM and customer_impact_count > 100:
            customer_impact_mitigation = 0.3

        total = (
            incident_resolution * 0.22
            + prioritization_accuracy * 0.15
            + speed_bonus * 0.08
            + system_stability * 0.12
            + customer_satisfaction * 0.08
            + causality_bonus * 0.10
            + sla_achievement * 0.08
            + team_coordination * 0.05
            + escalation_appropriateness * 0.04
            + compliance_risk_reduction * 0.03
            + cost_efficiency * 0.05
            + customer_impact_mitigation * 0.04
            - confidence_penalty * 0.06
            - business_penalty * 0.06
            - collapse_penalty * 0.05
            - cost_penalty * 0.04
            - security_penalty * 0.08
        )
        total = max(0.0, min(1.0, total))

        breakdown = RewardBreakdown(
            incident_resolution=round(incident_resolution, 4),
            prioritization_accuracy=round(prioritization_accuracy, 4),
            speed_bonus=round(speed_bonus, 4),
            system_stability=round(system_stability, 4),
            customer_satisfaction=round(customer_satisfaction, 4),
            causality_bonus=round(causality_bonus, 4),
            confidence_penalty=round(confidence_penalty, 4),
            business_penalty=round(business_penalty, 4),
            collapse_penalty=round(collapse_penalty, 4),
            cost_penalty=round(cost_penalty, 4),
            security_penalty=round(security_penalty, 4),
            # Enterprise components
            sla_achievement=round(sla_achievement, 4),
            team_coordination=round(team_coordination, 4),
            escalation_appropriateness=round(escalation_appropriateness, 4),
            compliance_risk_reduction=round(compliance_risk_reduction, 4),
            cost_efficiency=round(cost_efficiency, 4),
            customer_impact_mitigation=round(customer_impact_mitigation, 4),
            total=round(total, 4),
        )

        self.action_history.append(action)
        self.reward_history.append(total)
        return breakdown

    def _expected_priority(self, incident_types: List[str]) -> int:
        if "security_breach" in incident_types or "ddos_attack" in incident_types:
            return 4  # CRITICAL
        if "database_outage" in incident_types or "server_crash" in incident_types:
            return 3  # HIGH
        if "service_degradation" in incident_types or "traffic_spike" in incident_types:
            return 2  # MEDIUM
        return 1  # LOW

    def compute_trajectory_score(self) -> float:
        """Score the entire trajectory 0.0–1.0."""
        if not self.reward_history:
            return 0.0

        # Average reward
        avg_reward = sum(self.reward_history) / len(self.reward_history)

        # Sequence alignment bonus (did actions match optimal sequence?)
        seq_bonus = self._sequence_alignment_bonus()

        # Efficiency bonus (fewer steps = better)
        max_steps = self.task.get("max_steps", 20)
        efficiency = max(0.0, 1.0 - len(self.action_history) / max_steps)

        score = avg_reward * 0.6 + seq_bonus * 0.25 + efficiency * 0.15
        return round(max(0.0, min(1.0, score)), 4)

    def _sequence_alignment_bonus(self) -> float:
        if not self.optimal_sequence or not self.action_history:
            return 0.5
        matches = 0
        for i, opt in enumerate(self.optimal_sequence):
            if i < len(self.action_history):
                if self.action_history[i].type.value == opt:
                    matches += 1
        return matches / max(len(self.optimal_sequence), 1)

    def counterfactual_analysis(self, action: Action, incident_types: List[str]) -> Dict[str, Any]:
        """Compare agent action vs optimal action for the given incident types."""
        weights = {}
        for inc_type in incident_types:
            w = OPTIMAL_ACTION_WEIGHTS.get(inc_type, OPTIMAL_ACTION_WEIGHTS["default"])
            for at, score in w.items():
                weights[at] = max(weights.get(at, -999), score)

        optimal_action_type = max(weights, key=weights.get) if weights else ActionType.DEBUG_ISSUE
        optimal_score = weights.get(optimal_action_type, 0.0)
        agent_score = weights.get(action.type, 0.0)
        delta = agent_score - optimal_score

        return {
            "agent_action": action.type.value,
            "optimal_action": optimal_action_type.value,
            "agent_score": round(agent_score, 4),
            "optimal_score": round(optimal_score, 4),
            "delta": round(delta, 4),
            "suboptimal": action.type != optimal_action_type,
            "recommendation": (
                f"Optimal action was '{optimal_action_type.value}' (score: {optimal_score:.2f}). "
                f"Agent chose '{action.type.value}' (score: {agent_score:.2f}). "
                f"Delta: {delta:+.2f}."
            ) if action.type != optimal_action_type else "Agent chose the optimal action!",
        }

    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_steps": len(self.action_history),
            "trajectory_score": self.compute_trajectory_score(),
            "average_step_reward": round(sum(self.reward_history) / max(len(self.reward_history), 1), 4),
            "reward_history": [round(r, 4) for r in self.reward_history],
        }
