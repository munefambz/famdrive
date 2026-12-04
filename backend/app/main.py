"""FamDrive FastAPI application entrypoint."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.middleware import SlowAPIMiddleware

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.middleware import log_requests
from app.api.rate_limit import limiter
from app.api.routers import activity, auth, family, files, folders, health, storage
from app.config import settings

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    logger.info("FamDrive API starting (app_env=%s)", settings.APP_ENV)
    yield
    logger.info("FamDrive API stopped")


app = FastAPI(
    title="FamDrive API",
    version=__version__,
    description="Private family cloud storage API.",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
    telemetry={
        "tracing": False,
        "metrics": False,
        "logs": False,
        "operation_spans": False,
    },
)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.middleware("http")(log_requests)

register_exception_handlers(app)

for router in (
    health.router,
    auth.router,
    files.router,
    folders.router,
    family.router,
    storage.router,
    activity.router,
):
    app.include_router(router)
