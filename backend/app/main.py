import os
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.core.config import get_settings
from app.core.database import AsyncSessionLocal, init_db
from app.core.logging import configure_logging, get_logger
from app.core.security import InMemoryRateLimiter
from app.utils.seed import seed_initial_data

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)
rate_limiter = InMemoryRateLimiter(max_requests=settings.RATE_LIMIT_PER_MINUTE, window_seconds=60)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Initializing VoiceGuard backend", extra={"extra_fields": {"env": settings.APP_ENV}})
    await init_db()
    if settings.AUTO_SEED_ON_STARTUP:
        async with AsyncSessionLocal() as db:
            await seed_initial_data(db, ingest_sample_calls=True)
    yield
    logger.info("Shutting down VoiceGuard backend")


app = FastAPI(
    title="VoiceGuard API",
    description="AI Voice Agent Safety & Invariant Verification Platform",
    version=settings.AUDITOR_VERSION,
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    # Skip rate limit for health checks
    if request.url.path != "/health":
        client_ip = request.client.host if request.client else "unknown"
        if not rate_limiter.allow(client_ip):
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry later."},
            )

    content_length = request.headers.get("content-length")
    if content_length and int(content_length) > settings.MAX_REQUEST_BYTES:
        return JSONResponse(
            status_code=413,
            content={"detail": f"Request body exceeds maximum allowed size ({settings.MAX_REQUEST_BYTES} bytes)."},
        )

    return await call_next(request)


app.include_router(router)

# Serve built React SPA when running in single-container mode (root Dockerfile)
_static_dir = os.environ.get("STATIC_DIR", "")
if _static_dir and Path(_static_dir).is_dir():
    _assets_dir = Path(_static_dir) / "assets"
    if _assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        candidate = Path(_static_dir) / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(Path(_static_dir) / "index.html"))
