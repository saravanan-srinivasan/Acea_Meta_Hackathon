from fastapi import APIRouter, HTTPException, Query
from env.environment import ACEAEnvironment
from env.models import Action, ActionType, Observation, Priority
from typing import Dict, Any
import logging

logger = logging.getLogger("ACEA")

router = APIRouter()

# Global environment registry (keyed by session/difficulty)
_envs: Dict[str, ACEAEnvironment] = {}


def _get_env(difficulty: str) -> ACEAEnvironment:
    if difficulty not in _envs:
        _envs[difficulty] = ACEAEnvironment(difficulty=difficulty)
    return _envs[difficulty]


@router.post("/reset", response_model=Dict[str, Any], summary="Reset environment")
async def reset(difficulty: str = Query(default="medium", enum=["easy", "medium", "hard"])):
    """Reset the environment for a given difficulty and return initial observation."""
    try:
        env = _get_env(difficulty)
        obs = env.reset()
        logger.info("[API] /reset called for difficulty=%s", difficulty)
        return {
            "status": "ok",
            "difficulty": difficulty,
            "observation": obs.model_dump(),
        }
    except Exception as e:
        logger.error("[API] /reset error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/step", response_model=Dict[str, Any], summary="Execute action step")
async def step(
    action: Action,
    difficulty: str = Query(default="medium", enum=["easy", "medium", "hard"]),
):
    """Execute one action step and return observation, reward, done, info."""
    try:
        env = _get_env(difficulty)
        if env._observation is None:
            obs = env.reset()

        observation, reward, done, info = env.step(action)
        logger.info("[API] /step — step=%d reward=%.4f done=%s", env._step_count, reward, done)
        return {
            "status": "ok",
            "observation": observation.model_dump(),
            "reward": reward,
            "done": done,
            "info": info,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("[API] /step error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


def _select_action(env: ACEAEnvironment) -> Action:
    obs = env._observation
    if obs is None:
        return Action(
            type=ActionType.DEBUG_ISSUE,
            target="system",
            priority=Priority.MEDIUM,
            reasoning="No observation available, defaulting to investigation.",
            parameters={},
        )

    active = obs.active_incidents
    if not active:
        return Action(
            type=ActionType.DEBUG_ISSUE,
            target="system",
            priority=Priority.LOW,
            reasoning="No active incidents, defaulting to diagnostics.",
            parameters={},
        )

    severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    active_sorted = sorted(active, key=lambda i: severity_order.get(i.severity.lower(), 1), reverse=True)
    incident = active_sorted[0]

    best_type = ActionType.DEBUG_ISSUE
    if incident.type in ["security_breach", "ddos_attack", "network_partition"]:
        best_type = ActionType.ISOLATE_SYSTEM
    elif incident.type in ["server_crash", "service_degradation", "memory_leak"]:
        best_type = ActionType.RESTART_SERVICE
    elif incident.type in ["database_outage", "database_degradation", "cert_expiry"]:
        best_type = ActionType.DEBUG_ISSUE
    elif incident.type == "traffic_spike":
        best_type = ActionType.SCALE_SYSTEM
    elif incident.type in ["executive_escalation", "customer_escalation"]:
        best_type = ActionType.NOTIFY_USER

    target = incident.affected_services[0] if incident.affected_services else "system"
    priority = Priority.CRITICAL if incident.severity.lower() in ["critical", "high"] else Priority.MEDIUM
    reasoning = (
        f"Auto-selected {best_type.value} for incident '{incident.type}' "
        f"affecting {target} with severity {incident.severity}."
    )
    return Action(
        type=best_type,
        target=target,
        priority=priority,
        reasoning=reasoning,
        parameters={},
    )


@router.api_route("/auto_step", methods=["GET", "POST"], response_model=Dict[str, Any], summary="Execute one automatic action step")
async def auto_step(difficulty: str = Query(default="medium", enum=["easy", "medium", "hard"])):
    """Choose a fallback action automatically and execute one step."""
    try:
        env = _get_env(difficulty)
        if env._observation is None:
            env.reset()

        action = _select_action(env)
        observation, reward, done, info = env.step(action)
        logger.info("[API] /auto_step — step=%d action=%s reward=%.4f done=%s", env._step_count, action.type.value, reward, done)
        return {
            "status": "ok",
            "action": action.model_dump(),
            "observation": observation.model_dump(),
            "reward": reward,
            "done": done,
            "info": info,
        }
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error("[API] /auto_step error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/state", response_model=Dict[str, Any], summary="Get full environment state")
async def get_state(difficulty: str = Query(default="medium", enum=["easy", "medium", "hard"])):
    """Return complete internal environment state."""
    try:
        env = _get_env(difficulty)
        state = env.state()
        return {"status": "ok", **state}
    except Exception as e:
        logger.error("[API] /state error: %s", str(e))
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health", summary="Health check")
async def health():
    return {"status": "healthy", "service": "ACEA-backend"}


@router.get("/tasks", summary="List available tasks")
async def list_tasks():
    from env.tasks import TASKS
    return {
        "tasks": {
            k: {
                "name": v["name"],
                "description": v["description"],
                "difficulty": v["difficulty"],
                "max_steps": v["max_steps"],
            }
            for k, v in TASKS.items()
        }
    }
