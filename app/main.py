"""
CreativeGuard Core: Production-ready thumbnail ownership protection API.
Implements validation, registration, and appeals management for platform partners.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration

from app.api.v1.endpoints import router as api_router
from app.api.v1.appeals import router as appeals_router
from app.core.config import settings
from app.core.db import init_db
from app.core.logging import setup_logging, get_logger

# Setup logging
setup_logging()
logger = get_logger(__name__)


# Lifecycle management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifecycle.
    Handles database initialization and cleanup.
    """
    # Startup
    logger.info("Starting CreativeGuard Core", version=settings.app_version)
    init_db()
    logger.info("Database initialized")

    yield

    # Shutdown
    logger.info("Shutting down CreativeGuard Core")


# Initialize Sentry for error tracking
if settings.observability.sentry_dsn:
    sentry_sdk.init(
        dsn=settings.observability.sentry_dsn,
        environment=settings.observability.sentry_environment,
        traces_sample_rate=settings.observability.sentry_trace_sample_rate,
        integrations=[
            FastApiIntegration(),
            SqlalchemyIntegration(),
        ],
    )
    logger.info("Sentry error tracking initialized")


# Create FastAPI application
app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    description="Platform-integrated thumbnail ownership protection API",
    docs_url=settings.api_docs_url if not settings.debug else "/docs",
    redoc_url=settings.api_redoc_url if not settings.debug else "/redoc",
    openapi_url="/openapi.json" if not settings.debug else "/openapi.json",
    lifespan=lifespan,
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.security.cors_origins,
    allow_credentials=settings.security.cors_allow_credentials,
    allow_methods=settings.security.cors_allow_methods,
    allow_headers=settings.security.cors_allow_headers,
)


# Error handling middleware
@app.middleware("http")
async def error_handling_middleware(request: Request, call_next):
    """Global error handling middleware."""
    try:
        response = await call_next(request)
        return response
    except Exception as e:
        logger.exception("Unhandled exception", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={
                "error": "INTERNAL_SERVER_ERROR",
                "detail": "An unexpected error occurred",
                "request_id": request.headers.get("X-Request-ID"),
            },
        )


# Include routers
app.include_router(api_router)
app.include_router(appeals_router)


# Root endpoint
@app.get("/", tags=["System"])
async def root():
    """API root endpoint."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "operational",
        "docs": "/docs",
        "api": "/api/v1",
    }


# Health check (unauthenticated)
@app.get("/health", tags=["System"])
async def health():
    """Quick health check without authentication."""
    return {
        "status": "healthy",
        "service": "creativeguard-core",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug,
        log_level=settings.observability.log_level.lower(),
    )

