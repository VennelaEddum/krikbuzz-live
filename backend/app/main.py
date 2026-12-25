"""Krikbuzz Live FastAPI application entrypoint."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import List

from fastapi import FastAPI, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import SessionLocal, init_db
from app.models.ball import Ball
from app.models.match import Match
from app.routers import analytics, ask, auth, chat, fantasy, leaderboard, matches, notifications, polls, predictions, providers, summaries
from app.services.auth_service import ensure_admin_user
from app.services.ball_simulator import ball_simulator
from app.services.cricket_engine import ball_to_dict
from app.services.providers.registry import provider_registry
from app.services.real_match_sync import real_match_sync
from app.services.websocket_manager import ws_manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
# Never log full outbound URLs containing query-string secrets (e.g. apikey=)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logger = logging.getLogger(__name__)


def _fetch_missed_balls(match_id: str, since: int) -> List[dict]:
    with SessionLocal() as db:
        rows = (
            db.query(Ball)
            .filter(Ball.match_id == match_id, Ball.seq > since)
            .order_by(Ball.seq.asc())
            .all()
        )
        return [ball_to_dict(r) for r in rows]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    prod_issues = settings.validate_production_config()
    if prod_issues:
        for issue in prod_issues:
            logger.warning("PRODUCTION CONFIG WARNING: %s", issue)
        if settings.is_production and any("JWT_SECRET_KEY" in i for i in prod_issues):
            raise RuntimeError("Refusing to start in production with weak JWT_SECRET_KEY.")

    init_db()
    with SessionLocal() as db:
        ball_simulator.ensure_demo_match(db)
        if settings.bootstrap_admin_email and settings.bootstrap_admin_password:
            ensure_admin_user(
                db,
                email=settings.bootstrap_admin_email,
                password=settings.bootstrap_admin_password,
                name=settings.bootstrap_admin_name,
            )
            logger.info("Bootstrap admin ensured for %s", settings.bootstrap_admin_email)
    await ws_manager.start_redis_listener()
    await ball_simulator.start()
    await real_match_sync.start()
    try:
        yield
    finally:
        await real_match_sync.stop()
        await ball_simulator.stop()
        await ws_manager.stop_redis_listener()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI-Powered Real-Time Cricket Match Centre",
    lifespan=lifespan,
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if request.url.path.startswith("/api/auth/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})

_cors_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=("*" not in _cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(auth.router)
app.include_router(matches.router)
app.include_router(predictions.router)
app.include_router(leaderboard.router)
app.include_router(chat.router)
app.include_router(ask.router)
app.include_router(analytics.router)
app.include_router(fantasy.router)
app.include_router(notifications.router)
app.include_router(summaries.router)
app.include_router(polls.router)
app.include_router(providers.router)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict:
    return {"status": "ok"}


@app.get("/api/status", tags=["Health"])
def system_status() -> dict:
    """Operational metadata endpoint (does not expose secrets)."""
    return {
        "status": "ok",
        "environment": settings.environment,
        "instance_id": settings.instance_id,
        "ws_connections": ws_manager.connection_count(),
        "ai_provider": "gemini" if settings.gemini_api_key else "fallback",
        "database": "sqlite" if settings.is_sqlite else "postgresql",
        "redis_pubsub": bool(settings.redis_url),
        "redis_connected": ws_manager._redis_client is not None,
        "simulator_enabled": settings.simulator_enabled,
        "simulator_interval_seconds": settings.simulator_interval_seconds,
        "cricket_provider": provider_registry.get_status(),
    }


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    matchId: str = Query(default="demo", min_length=1, max_length=64),
    since: int = Query(default=0, ge=0),
):
    # Validate match exists before accepting long-lived stream
    def _match_exists(mid: str) -> bool:
        with SessionLocal() as db:
            return db.query(Match.id).filter(Match.id == mid).first() is not None

    exists = await _check_async(_match_exists, matchId)
    if not exists:
        await websocket.close(code=4004, reason=f"Match '{matchId}' not found.")
        return

    client = await ws_manager.connect_and_replay(
        websocket=websocket,
        match_id=matchId,
        since=since,
        fetch_missed_balls=_fetch_missed_balls,
    )
    try:
        while not client.closed:
            # Handle optional client pings or ignore unexpected payloads safely
            msg = await websocket.receive_text()
            if msg.strip().lower() == "ping":
                client.enqueue_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
    finally:
        await ws_manager.disconnect(client)


async def _check_async(fn, arg):
    import asyncio
    return await asyncio.to_thread(fn, arg)
