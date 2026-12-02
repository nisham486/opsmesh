"""OpsMesh FastAPI application entrypoint with lifecycle management, CORS, rate limiting, and API logging."""
import time
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import agent, approvals, auth, executions, health, integrations, monitoring, webhooks, workflows
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, init_db
from app.core.rate_limit import enforce_rate_limit
from app.models.models import ApiLog
from app.services.seed import seed_initial_data

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with AsyncSessionLocal() as db:
        await seed_initial_data(db)
    yield


app = FastAPI(
    title="OpsMesh API",
    description="Intelligent Multi-System Integration & Autonomous Workflow Platform",
    version="1.0.0",
    lifespan=lifespan,
    dependencies=[Depends(enforce_rate_limit)],
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def api_audit_log_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)

    if request.url.path.startswith("/api/") and not request.url.path.startswith("/api/monitoring/logs"):
        try:
            async with AsyncSessionLocal() as db:
                db.add(
                    ApiLog(
                        method=request.method,
                        path=request.url.path,
                        status_code=response.status_code,
                        latency_ms=latency_ms,
                    )
                )
                await db.commit()
        except Exception:
            pass
    return response


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(integrations.router)
app.include_router(workflows.router)
app.include_router(executions.router)
app.include_router(webhooks.router)
app.include_router(agent.router)
app.include_router(approvals.router)
app.include_router(monitoring.router)
