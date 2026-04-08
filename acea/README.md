# 🔥 Autonomous Enterprise ChaosOps Arena (ACEA)

> An AI training environment where agents act as enterprise SRE engineers navigating real-world infrastructure chaos.

---

## 🎯 Problem Statement

Modern enterprise reliability engineering involves simultaneous, multi-dimensional crises: cascading service failures, security breaches, customer escalations, and infrastructure instability — all at once, under time pressure. Training AI agents for this requires environments that mirror this complexity faithfully.

**ACEA** provides a production-grade OpenEnv-compatible RL environment that simulates realistic enterprise incidents with a probabilistic chaos engine, multi-objective reward functions, and counterfactual action analysis.

---

## 💡 Why This Is Real-World Impactful

- AI-assisted incident response can reduce MTTR (Mean Time To Recovery) by 60-80%
- Incorrect prioritization during crises costs enterprises millions per hour
- Training agents on toy environments doesn't transfer — ACEA simulates real complexity
- Counterfactual analysis provides explainability required for enterprise adoption

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     ACEA Architecture                           │
│                                                                 │
│  ┌──────────────┐    POST /reset, /step    ┌─────────────────┐ │
│  │   AI Agent   │ ◄──────────────────────► │   FastAPI App   │ │
│  │ (inference.py│    GET  /state           │  (backend/)     │ │
│  │  or OpenAI)  │                          └────────┬────────┘ │
│  └──────────────┘                                   │          │
│                                                     ▼          │
│  ┌──────────────┐                          ┌─────────────────┐ │
│  │  React UI    │ ◄────────── GET /state ──│  ACEAEnvironment│ │
│  │  Dashboard   │                          │  (env/)         │ │
│  └──────────────┘                          └──┬──────────────┘ │
│                                              │                 │
│                        ┌─────────────────────┼────────────┐   │
│                        │                     │            │   │
│                   ┌────▼─────┐   ┌───────────▼──┐  ┌─────▼─┐ │
│                   │ Chaos    │   │    Grader    │  │Tasks │ │
│                   │ Engine   │   │ (trajectory) │  │      │ │
│                   └──────────┘   └──────────────┘  └──────┘ │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🧠 Environment Design

### Observation Space
| Field | Type | Description |
|-------|------|-------------|
| `alerts` | `List[Alert]` | Active system warnings with severity |
| `logs` | `List[LogEntry]` | AWS/Kubernetes-style log entries |
| `tickets` | `List[Ticket]` | Customer complaints with escalation status |
| `system_health` | `SystemHealth` | CPU, memory, latency, uptime, error rate |
| `active_incidents` | `List[Incident]` | Unresolved incidents requiring action |
| `risk_level` | `enum` | `low / medium / high / critical` |
| `chaos_events` | `List[ChaosEvent]` | Injected chaos events this step |
| `time_elapsed` | `int` | Seconds since episode start |

### Action Space
```json
{
  "type": "isolate_system",
  "target": "auth-service",
  "priority": 4,
  "reasoning": "Active credential stuffing attack detected on auth-service. Isolation prevents lateral movement to user-db.",
  "parameters": {}
}
```

---

## 🎯 Task Descriptions

### 🟢 EASY — Single Service Degradation
- **Scenario**: payment-service has elevated error rate (23%) and high latency (2.4s)
- **Root cause**: Connection pool exhaustion + postgres timeout
- **Expected actions**: `debug_issue` → `restart_service` → `notify_user`
- **Chaos intensity**: 0.4x (minimal)

### 🟡 MEDIUM — Multi-Service Cascade Failure
- **Scenario**: postgres-primary replication lag cascading to order-service, inventory-service, API gateway
- **Complexity**: Requires identifying root cause (DB) vs symptoms (API/order latency)
- **Expected actions**: `isolate_system` → `scale_system` → `debug_issue` → `restart_service` → `notify_user`
- **Chaos intensity**: 1.0x (standard)

### 🔴 HARD — Triple-Threat Crisis
- **Scenario**: Active security breach + K8s quorum failure + executive escalation simultaneously
- **Complexity**: Security isolation must precede recovery; legal & exec comms required in parallel
- **Expected actions**: `isolate_system` (auth) → `isolate_system` (user-db) → `scale_system` → `restart_service` → `notify_user` (exec) → `debug_issue` → `notify_user` (legal)
- **Chaos intensity**: 2.2x (severe) + time ramp

---

## 🧮 Reward Function

The reward is continuous and normalized to **[0.0, 1.0]** per step:

```
R = 0.30 × incident_resolution
  + 0.20 × prioritization_accuracy
  + 0.10 × speed_bonus
  + 0.15 × system_stability
  + 0.10 × customer_satisfaction
  - 0.05 × cost_penalty
  - 0.10 × security_penalty
```

| Component | Weight | Description |
|-----------|--------|-------------|
| `incident_resolution` | 30% | Action-incident type match quality |
| `prioritization_accuracy` | 20% | Priority vs expected severity alignment |
| `speed_bonus` | 10% | Earlier steps yield higher bonus |
| `system_stability` | 15% | CPU/error/latency/uptime composite |
| `customer_satisfaction` | 10% | Notification actions when tickets are open |
| `cost_penalty` | -5% | Unnecessary scaling/restarts penalized |
| `security_penalty` | -10% | Ignoring security incidents penalized |

**Trajectory Score** (episode-level): `0.6 × avg_reward + 0.25 × sequence_alignment + 0.15 × efficiency`

---

## 🔧 Example Run Output

```
[START] ACEA Inference starting — running all 3 tasks
[START] Episode starting — difficulty=easy model=gpt-4o

[STEP] Step 1 — calling agent...
[STEP] Step=1 | Action=debug_issue → payment-service | Reward=0.6234 | Done=False
[STEP] Reasoning: High error rate and latency on payment-service. Diagnosing connection pool issue before restart.
[STEP] RewardBreakdown: incident_res=0.80 | priority_acc=0.90 | stability=0.32 | total=0.6234

[STEP] Step 2 — calling agent...
[STEP] Step=2 | Action=restart_service → payment-service | Reward=0.7821 | Done=False
[STEP] Reasoning: Root cause identified as connection pool exhaustion. Restart will clear connections.
[STEP] RewardBreakdown: incident_res=0.90 | priority_acc=0.85 | stability=0.61 | total=0.7821

[END] Episode complete — difficulty=easy | Steps=4 | TotalReward=2.8441 | TrajectoryScore=0.8102

FINAL RESULTS
  EASY:   Steps=4  | TotalReward=2.8441 | TrajectoryScore=0.8102
  MEDIUM: Steps=9  | TotalReward=5.2109 | TrajectoryScore=0.7234
  HARD:   Steps=14 | TotalReward=7.9003 | TrajectoryScore=0.6891
```

---

## 🚀 Deployment

### Local
```bash
# Install dependencies
pip install -r requirements.txt

# Run backend from the ACEA root directory
uvicorn backend.main:app --host 0.0.0.0 --port 7860 --reload

# Open the UI in your browser
# http://localhost:7860/

# Or run from the workspace root with the provided launcher
python ../run_acea.py backend
# Or on Windows:
../run_acea.bat

# Run inference (requires OPENAI_API_KEY)
export OPENAI_API_KEY=sk-...
python inference.py

# API docs available at:
# http://localhost:7860/docs
```

### Docker
```bash
docker build -t acea .
docker run -p 7860:7860 -e OPENAI_API_KEY=sk-... acea
```

### HuggingFace Spaces
- Push to a HuggingFace Space with Docker SDK selected
- Set `OPENAI_API_KEY` in Space secrets
- The backend starts automatically on port 7860

---

## 🖥️ UI Dashboard

The React dashboard fetches from `/state` every 2 seconds and renders:

1. **Live Incident Panel** — Active incidents with severity badges and elapsed time
2. **Agent Decision Panel** — Last N actions with reasoning and reward scores
3. **System Health Panel** — Real-time CPU, memory, latency, uptime gauges
4. **Reward Breakdown Panel** — Per-step reward component visualization
5. **Chaos Events Panel** — Injected chaos events with severity and impact

Open `frontend/index.html` in a browser with the backend running at `localhost:7860`.

---

## 📂 Project Structure

```
acea/
├── backend/
│   ├── main.py           # FastAPI application
│   └── api_routes.py     # POST /reset, POST /step, GET /state
├── env/
│   ├── environment.py    # ACEAEnvironment (OpenEnv API)
│   ├── models.py         # Pydantic schemas
│   ├── tasks.py          # Easy / Medium / Hard task definitions
│   ├── grader.py         # Trajectory-based grader (0.0–1.0)
│   └── chaos_engine.py   # Probabilistic chaos injection engine
├── frontend/
│   └── index.html        # Self-contained React dashboard
├── inference.py          # OpenAI agent runner
├── openenv.yaml          # OpenEnv specification
├── Dockerfile            # Production Docker image
├── requirements.txt
└── README.md
```

---

## 📜 License

MIT
