import logging
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from backend.api_routes import router

# ─── Logging ───────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s — %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("ACEA")

# ─── App ───────────────────────────────────────────────────────────
app = FastAPI(
    title="Autonomous Enterprise ChaosOps Arena",
    description=(
        "AI training environment for DevOps & Incident Response agents. "
        "Implements full OpenEnv API: reset(), step(), state()."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="")

frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(frontend_dir / "index.html")

@app.on_event("startup")
async def startup():
    logger.info("[START] ACEA backend starting up — OpenEnv API ready")

@app.on_event("shutdown")
async def shutdown():
    logger.info("[END] ACEA backend shutting down")
