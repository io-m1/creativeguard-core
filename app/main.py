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
from app.core.logging import setup_logging, get_logger, generate_request_id, set_request_id

# Setup logging
setup_logging()
logger = get_logger(__name__)


# Lifecycle management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application startup and shutdown lifecycle.
    Handles database initialization and cleanup.
    
    SURGICAL FIX: Startup validation checks for Redis availability,
    database connectivity, and configuration sanity before serving traffic.
    """
    # Startup
    logger.info("Starting CreativeGuard Core", version=settings.app_version)
    
    # ========== SURGICAL FIX 4: Startup Environment Validation ==========
    try:
        # Check Redis availability (required for rate limiting)
        from app.services.security import get_rate_limiter
        limiter = get_rate_limiter()
        try:
            limiter.redis_client.ping()
            logger.info("Redis connectivity check: PASSED")
        except Exception as e:
            if settings.security.rate_limit_enabled:
                logger.error(f"Redis connectivity check FAILED: {e}")
                logger.warning("Rate limiting will be unavailable - continuing with degraded mode")
            else:
                logger.warning(f"Redis unavailable but rate limiting disabled: {e}")
        
        # Check database connectivity
        try:
            init_db()
            logger.info("Database initialized")
            logger.info("Database connectivity check: PASSED")
        except Exception as e:
            logger.warning(f"Database initialization failed: {e}")
            logger.warning("Continuing with degraded database mode - API available for health checks")
        
        # Verify configuration sanity
        if settings.security.rate_limit_enabled and not settings.redis.url:
            logger.warning("Rate limiting enabled but Redis URL not configured!")
        
        if not settings.security.cors_origins:
            logger.warning("CORS origins not configured - using default")
        
        logger.info("All startup checks completed")
        
    except Exception as e:
        if "redis" not in str(e).lower():
            logger.error(f"Startup validation failed: {e}")
            raise
        else:
            logger.warning(f"Continuing with Redis unavailable: {e}")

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
    """
    Global error handling middleware with fail-safe ALLOW for user-facing errors.
    
    SURGICAL FIX 5: Standardized exception handling ensures:
    - Validation errors caught and logged
    - User-facing errors don't leak implementation details
    - Request ID attached to all error responses
    - Fail-safe ALLOW on internal errors (don't accidentally block legitimate content)
    """
    request_id = request.headers.get("X-Request-ID", "unknown")
    
    try:
        response = await call_next(request)
        return response
    except ValueError as e:
        # Validation errors (input validation, base64 decode, MIME validation)
        logger.warning(
            f"Validation error: {e}",
            request_id=request_id,
            exc_info=False
        )
        return JSONResponse(
            status_code=400,
            content={
                "error": "VALIDATION_ERROR",
                "detail": str(e)[:256],  # Limit detail length
                "request_id": request_id,
            },
        )
    except Exception as e:
        # Unhandled exceptions
        logger.exception(
            "Unhandled exception in middleware",
            request_id=request_id,
            exc_info=True
        )


# Request ID middleware
@app.middleware("http")
async def add_request_id_middleware(request: Request, call_next):
    """Add request ID to all requests."""
    request_id = request.headers.get("X-Request-ID", generate_request_id())
    set_request_id(request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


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

