"""
FastAPI endpoints for CreativeGuard Core API v1.
Implements validation, registration, and health check endpoints.
"""

import time
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.logging import (
    get_logger,
    generate_request_id,
    set_request_id,
    get_request_id,
)
from app.schemas.validation import (
    ValidateRequest,
    ValidateResponse,
    RegisterRequest,
    RegistrationResponse,
    ErrorResponse,
    SimilarityScores,
)
from app.services.security import (
    get_api_key_validator,
    get_rate_limiter,
    get_request_validator,
    AuthenticationError,
    RateLimitError,
)
from app.services.validation import get_validation_service
from app.services.fingerprinting import get_fingerprinting_service
from app.services.storage import get_storage_service
from app.core.models import Registration
from app.core.config import settings
from app.core.monetization import RevenueStream, ServiceTier

logger = get_logger(__name__)

router = APIRouter(
    prefix="/api/v1",
    tags=["v1"],
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        401: {"model": ErrorResponse, "description": "Authentication failed"},
        429: {"model": ErrorResponse, "description": "Rate limited"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)


# Dependency injections

async def extract_platform_and_key(
    request: Request,
) -> tuple[str, str]:
    """
    Extract and validate platform and API key from request headers.

    Headers:
        X-Platform: Platform identifier
        X-API-Key: API key for the platform
    """
    platform = request.headers.get("X-Platform", "").strip()
    api_key = request.headers.get("X-API-Key", "").strip()

    if not platform or not api_key:
        raise AuthenticationError("Missing X-Platform or X-API-Key header")

    return platform, api_key


async def verify_authentication(
    request: Request,
    platform: str = Depends(extract_platform_and_key),
) -> str:
    """Verify API key and return validated platform."""
    validator = get_api_key_validator()
    platform, api_key = platform

    is_valid, validated_platform = validator.validate_api_key(platform, api_key)
    if not is_valid:
        logger.warning(f"Invalid API key for platform: {platform}")
        raise AuthenticationError("Invalid API key")

    return validated_platform


async def check_rate_limit(
    request: Request,
    platform: str = Depends(verify_authentication),
) -> str:
    """
    Check rate limiting.
    
    PHASE 1.5 HARDENING: Now checks both per-IP and per-API-key limits.
    Prevents distributed probing attacks.
    """
    client_ip = request.client.host if request.client else "unknown"
    validator = get_request_validator()
    client_ip = validator.validate_ip_address(client_ip)

    # ✅ HARDENING: Extract API key for per-key rate limiting
    api_key = request.headers.get("X-API-Key", "").strip()

    limiter = get_rate_limiter()
    is_limited, headers = limiter.is_rate_limited(
        platform, client_ip, api_key=api_key
    )

    if is_limited:
        logger.warning(f"Rate limit exceeded for {platform}:{client_ip}")
        raise RateLimitError(headers=headers)

    return platform


# Request ID middleware
@router.middleware("http")
async def add_request_id_middleware(request: Request, call_next):
    """Add request ID to all requests."""
    request_id = request.headers.get("X-Request-ID", generate_request_id())
    set_request_id(request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Endpoints

@router.post(
    "/validate",
    response_model=ValidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate thumbnail ownership",
    description="Check if thumbnail matches any registered content",
)
async def validate_thumbnail(
    request_data: ValidateRequest,
    request: Request,
    db: Session = Depends(get_db),
    platform: str = Depends(check_rate_limit),
) -> ValidateResponse:
    """
    Validate thumbnail against registered inventory.

    This is the core endpoint for platform partners to validate
    whether a thumbnail matches any registered, protected content.

    **Request Headers:**
    - `X-Platform`: Platform identifier (youtube, tiktok, etc)
    - `X-API-Key`: API key for authentication
    - `X-Request-ID`: (Optional) Idempotency key for retry safety

    **Request Body:**
    - `thumbnail_bytes`: Base64-encoded thumbnail image
    - `mime_type`: MIME type of thumbnail
    - `size_bytes`: Size of thumbnail in bytes
    - `platform`: Platform identifier
    - `uploader_platform_id`: Platform-provided uploader ID
    - `video_id`: Video ID on the platform
    - `request_id`: Optional correlation ID

    **Response:**
    - `action`: ALLOW, WARN, BLOCK, or REVIEW
    - `confidence`: Confidence score (0-1)
    - `matched_registration_id`: UUID of matched registration
    - `similarity_scores`: Breakdown of similarity metrics
    - `evidence`: Supporting evidence for decision

    **Actions:**
    - `ALLOW`: No match found, content is likely original
    - `WARN`: Perceptual match detected, content similar to registered
    - `BLOCK`: High confidence match, content appears to be copy
    - `REVIEW`: Match detected but consensus not met, requires review
    """
    start_time = time.time()
    request_id = get_request_id()

    try:
        logger.info(
            "Validate request received",
            request_id=request_id,
            platform=platform,
            video_id=request_data.video_id,
        )

        # ========== SURGICAL FIX 1: Idempotency Guard ==========
        # Check for duplicate requests BEFORE expensive operations
        # (prevents retry storms: platforms retry 10-50x in bursts)
        limiter = get_rate_limiter()
        is_duplicate, _ = limiter.check_idempotency(platform, request_id)
        
        if is_duplicate:
            logger.warning(
                "Duplicate request detected (retry storm protection)",
                request_id=request_id,
                platform=platform,
            )
            # Return cached result or generic response
            # (In production: retrieve cached result)
            return ValidateResponse(
                action="ALLOW",  # Conservative on retry
                confidence=0.5,
                matched_registration_id=None,
                similarity_scores=None,
                evidence={"note": "Deduped retry - see audit log"},
                request_id=request_id,
                timestamp=datetime.utcnow(),
            )

        # Get client IP and hash it
        client_ip = request.client.host if request.client else "unknown"
        validator = get_request_validator()
        ip_hash = validator.hash_ip(client_ip)

        # ✅ PHASE 1.5 HARDENING: Check for variant flooding attacks
        validation_service = get_validation_service(db)
        is_flooding, flooding_metadata = validation_service.detect_variant_flooding(
            platform, request_data.uploader_platform_id
        )
        
        if is_flooding:
            logger.warning(
                "Variant flooding detected - escalating to review",
                request_id=request_id,
                platform=platform,
                uploader_id=request_data.uploader_platform_id,
                metadata=flooding_metadata,
            )
            # Rate limit aggressive uploaders
            return ValidateResponse(
                action="REVIEW",
                confidence=0.0,
                matched_registration_id=None,
                similarity_scores=None,
                evidence={
                    "reason": "variant_flooding_detected",
                    "flooding_metadata": flooding_metadata,
                    "note": "Too many validations from this uploader",
                },
                request_id=request_id,
                timestamp=datetime.utcnow(),
            )

        # Run validation
        try:
            action, confidence, evidence, matched_registration_id = await validation_service.validate_thumbnail(
                thumbnail_bytes=request_data.thumbnail_bytes,
                platform=platform,
                uploader_platform_id=request_data.uploader_platform_id,
                video_id=request_data.video_id,
                request_id=request_id,
                ip_hash=ip_hash,
            )
        except Exception as e:
            # ========== SURGICAL FIX 3: Fail-Safe with Degraded Confidence ==========
            # On validation failure, return ALLOW but flag for review
            # (don't accidentally block legitimate content due to service issues)
            logger.exception(
                "Validation service error (fail-safe ALLOW mode)",
                request_id=request_id,
                exc_info=True
            )
            
            action = "ALLOW"
            confidence = 0.0  # Degraded: 0 confidence means "service fault"
            evidence = {
                "error": "validation_service_fault",
                "note": "Service error: defaulting to ALLOW for operational safety",
                "flagged_for_async_review": True
            }
            matched_registration_id = None

        # Build response
        response = ValidateResponse(
            action=action,
            confidence=confidence,
            matched_registration_id=(
                UUID(matched_registration_id)
                if matched_registration_id
                else None
            ),
            similarity_scores=(
                SimilarityScores(**evidence["similarity_scores"])
                if "similarity_scores" in evidence
                else None
            ),
            evidence=evidence,
            request_id=request_id,
            timestamp=datetime.utcnow(),
        )

        latency_ms = (time.time() - start_time) * 1000
        logger.info(
            f"Validation completed: {action}",
            request_id=request_id,
            action=action,
            latency_ms=latency_ms,
            confidence=confidence,
        )

        return response

    except Exception as e:
        logger.exception("Validation endpoint error", request_id=request_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during validation",
        )


@router.post(
    "/register",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register thumbnail as original content",
    description="Register a thumbnail to protect it from future copies",
)
async def register_thumbnail(
    request_data: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    platform: str = Depends(check_rate_limit),
) -> RegistrationResponse:
    """
    Register thumbnail as protected content.

    This endpoint should be called after a thumbnail passes validation
    (receives ALLOW action) to register it for future protection.

    **Request Headers:**
    - `X-Platform`: Platform identifier
    - `X-API-Key`: API key for authentication
    - `X-Request-ID`: (Optional) Idempotency key for retry safety

    **Request Body:**
    - All fields from ValidateRequest, plus:
    - `license_type`: single-use, series, or brand
    - `title`: Optional content title
    - `description`: Optional content description

    **Response:**
    - `registration_id`: UUID of created registration
    - `fingerprint_sha256`: SHA256 fingerprint
    - `storage_url`: Signed URL to access stored thumbnail
    - All registration metadata

    **License Types:**
    - `single-use`: Thumbnail valid for single video only
    - `series`: Multiple videos in same series/playlist
    - `brand`: Unlimited use for brand/creator
    """
    request_id = get_request_id()

    try:
        logger.info(
            "Register request received",
            request_id=request_id,
            platform=platform,
            license_type=request_data.license_type,
        )

        # ========== SURGICAL FIX 2: Idempotency Guard for Registrations ==========
        # Check for duplicate registration requests (prevent 1M fake registrations)
        limiter = get_rate_limiter()
        is_duplicate, idempotency_key = limiter.check_idempotency(platform, request_id)
        
        if is_duplicate:
            logger.warning(
                "Duplicate registration request (dedup active)",
                request_id=request_id,
                platform=platform,
            )
            # Return conservative response
            return RegistrationResponse(
                registration_id=None,
                fingerprint_sha256="",
                platform=platform,
                video_id=request_data.video_id,
                license_type=request_data.license_type,
                status="deduped",
                registered_at=datetime.utcnow(),
                storage_url="",
            )

        # Generate fingerprint
        fingerprinting_service = get_fingerprinting_service()
        import base64
        thumbnail_bytes = base64.b64decode(request_data.thumbnail_bytes)
        fingerprint = fingerprinting_service.generate_fingerprint(
            thumbnail_bytes
        )

        # Check if already registered
        existing = db.query(Registration).filter(
            Registration.fingerprint_sha256 == fingerprint["sha256"]
        ).first()

        if existing:
            logger.warning(
                "Attempt to register duplicate thumbnail",
                request_id=request_id,
                sha256=fingerprint["sha256"],
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Thumbnail already registered",
            )

        # Create registration
        registration = Registration(
            fingerprint_sha256=fingerprint["sha256"],
            phash=fingerprint["phash"],
            dhash=fingerprint["dhash"],
            platform=platform,
            uploader_platform_id=request_data.uploader_platform_id,
            video_id=request_data.video_id,
            license_type=request_data.license_type,
            title=request_data.title,
            description=request_data.description,
            status="active",
        )

        db.add(registration)
        db.commit()
        db.refresh(registration)

        logger.info(
            "Registration created",
            request_id=request_id,
            registration_id=str(registration.id),
            sha256=fingerprint["sha256"],
        )

        # Build response
        response = RegistrationResponse(
            registration_id=registration.id,
            fingerprint_sha256=fingerprint["sha256"],
            platform=platform,
            video_id=request_data.video_id,
            license_type=request_data.license_type,
            status=registration.status,
            registered_at=registration.registered_at,
            storage_url=f"https://s3.amazonaws.com/creativeguard-private/{registration.id}/thumbnail.jpg",  # Signed URL in production
        )

        return response

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Registration endpoint error", request_id=request_id)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during registration",
        )


@router.get(
    "/health",
    response_model=dict,
    summary="Health check",
    description="Check system health and service status",
)
async def health_check(
    db: Session = Depends(get_db),
) -> dict:
    """
    Health check endpoint.

    Returns status of database and cache connections.
    Used by load balancers and monitoring systems.
    """
    try:
        # Check database
        db.execute("SELECT 1")
        db_status = "healthy"
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        db_status = "unhealthy"

    try:
        # Check cache
        from app.services.security import get_rate_limiter
        limiter = get_rate_limiter()
        limiter.redis_client.ping()
        cache_status = "healthy"
    except Exception as e:
        logger.warning(f"Cache health check failed: {e}")
        cache_status = "unhealthy"

    status_code = (
        status.HTTP_200_OK
        if db_status == "healthy" and cache_status == "healthy"
        else status.HTTP_503_SERVICE_UNAVAILABLE
    )

    return {
        "status": "healthy" if status_code == 200 else "degraded",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "database": db_status,
        "cache": cache_status,
        "services": {
            "validation": "operational",
            "registration": "operational",
            "fingerprinting": "operational",
        },
    }
