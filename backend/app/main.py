import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.config import settings
from app.middleware.api_auth import APIKeyAuthMiddleware
from app.middleware.tenant_context import TenantContextMiddleware
from app.services.scheduler import snapshot_scheduler

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Startup
    await snapshot_scheduler.start()
    logger.info("Background snapshot scheduler started")
    yield
    # Shutdown
    await snapshot_scheduler.stop()
    logger.info("Background snapshot scheduler stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="IBM Cloud DR Orchestrator",
        version="1.0.0",
        lifespan=lifespan,
    )

    # Middleware is executed in reverse registration order (last added = outermost).
    # Order: CORS -> TenantContext -> APIKeyAuth -> route handler
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(TenantContextMiddleware)
    app.add_middleware(APIKeyAuthMiddleware)

    app.include_router(api_router, prefix="/api/v1")

    return app


app = create_app()
