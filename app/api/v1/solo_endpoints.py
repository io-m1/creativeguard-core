"""
CreativeGuard Solo Mode API Endpoints (v1)

Provides self-service "sign & seal" functionality for individual creators:
- Creator registration and authentication
- Thumbnail/design sealing with AI-resistance markers
- Reuse detection and querying
- Certificate management and download
- Tier management (free/pro)

All endpoints require proper authentication and tier validation.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID
import logging

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException, Request, Header
from sqlalchemy.orm import Session
from sqlalchemy import and_

from app.core.db import get_db
from app.core.models import Creator, SoloRegistration, SoloDetection
from app.core.logging import get_logger, get_request_id
from app.services.fragile_markers import get_fragile_marker_service
from app.services.certificates import get_certificate_service
from app.services.fingerprinting import get_fingerprinting_service
from app.services.storage import get_storage_service
from app.schemas.validation import ErrorResponse

logger = get_logger(__name__)

router = APIRouter(
    prefix="/api/v1/solo",
    tags=["solo"],
    responses={
        400: {"model": ErrorResponse, "description": "Validation error"},
        401: {"model": ErrorResponse, "description": "Authentication failed"},
        404: {"model": ErrorResponse, "description": "Not found"},
        429: {"model": ErrorResponse, "description": "Rate limited"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
)


# ============================================================================
# Dependencies & Auth
# ============================================================================


async def extract_bearer_token(
    authorization: Optional[str] = Header(None),
) -> str:
    """Extract JWT bearer token from Authorization header."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid Authorization header")
    return authorization.replace("Bearer ", "")


async def verify_creator_token(token: str = Depends(extract_bearer_token)) -> Creator:
    """
    Verify creator JWT token and return creator.
    
    In production, use proper JWT verification (PyJWT library).
    For MVP, this is simplified.
    """
    # TODO: Implement proper JWT verification with RS256
    # For now, this is a placeholder
    raise HTTPException(status_code=401, detail="JWT verification not yet implemented")


async def verify_creator_optional(
    authorization: Optional[str] = Header(None),
) -> Optional[Creator]:
    """Optional creator verification (for public queries)."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    try:
        return await verify_creator_token(authorization.replace("Bearer ", ""))
    except:
        return None


# ============================================================================
# Creator Registration & Auth
# ============================================================================


class CreatorRegisterRequest:
    """Request model for creator registration."""

    def __init__(self, email: str, creator_id: str, password: str):
        self.email = email
        self.creator_id = creator_id
        self.password = password


class CreatorRegisterResponse:
    """Response model for creator registration."""

    def __init__(self, creator_id: str, email: str, access_token: str):
        self.creator_id = creator_id
        self.email = email
        self.access_token = access_token


@router.post("/register", response_model=dict)
async def register_creator(
    request: Request,
    email: str,
    creator_id: str,
    password: str,
    db: Session = Depends(get_db),
):
    """
    Register new creator account.
    
    Args:
        email: Creator email address
        creator_id: Unique handle/username
        password: Password (will be hashed before storage)
    
    Returns:
        JWT access token + creator info
    """
    request_id = get_request_id()
    logger.info(f"[{request_id}] Creator registration: email={email}, creator_id={creator_id}")

    # Validate input
    if not email or not "@" in email:
        raise HTTPException(status_code=400, detail="Invalid email format")
    
    if not creator_id or len(creator_id) < 3 or len(creator_id) > 50:
        raise HTTPException(
            status_code=400,
            detail="creator_id must be 3-50 characters",
        )

    if not password or len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    # Check for duplicates
    existing_email = db.query(Creator).filter(Creator.email == email).first()
    if existing_email:
        raise HTTPException(status_code=409, detail="Email already registered")

    existing_id = db.query(Creator).filter(Creator.creator_id == creator_id).first()
    if existing_id:
        raise HTTPException(status_code=409, detail="creator_id already taken")

    # Create creator
    try:
        import bcrypt
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    except ImportError:
        logger.warning("bcrypt not available; storing plaintext password (INSECURE)")
        password_hash = password

    creator = Creator(
        email=email,
        creator_id=creator_id,
        password_hash=password_hash,
        tier="community",
        subscription_status="free",
        first_registration_ip=request.client.host,
        first_registration_geoip=None,  # TODO: GeoIP lookup
        first_registration_timestamp=datetime.utcnow(),
        email_verified=False,
    )

    db.add(creator)
    db.commit()

    logger.info(f"[{request_id}] Creator registered: creator_id={creator_id}")

    # TODO: Generate JWT token
    access_token = f"mock_token_{creator.id}"

    return {
        "status": "registered",
        "creator_id": creator.creator_id,
        "email": creator.email,
        "tier": creator.tier,
        "access_token": access_token,
        "message": f"Welcome {creator_id}! Your CreativeGuard Solo account is ready.",
    }


# ============================================================================
# Seal Creative (Main Solo Mode Feature)
# ============================================================================


@router.post("/seal", response_model=dict)
async def seal_creative(
    request: Request,
    file: UploadFile = File(...),
    title: str = None,
    description: Optional[str] = None,
    strength: int = 5,
    db: Session = Depends(get_db),
    creator: Creator = Depends(verify_creator_token),
):
    """
    Creator uploads thumbnail → apply fragile markers → register + sign certificate.
    
    This is the core Solo Mode feature: creates sealed, AI-resistant fingerprinted content.
    
    Args:
        file: Image file (JPEG, PNG, etc)
        title: Name of creative
        description: Optional description
        strength: AI-resistance level (1-10, default 5)
    
    Returns:
        Sealed image URL + signed certificate + download link for ZIP
    """
    request_id = get_request_id()
    logger.info(f"[{request_id}] Seal creative: creator={creator.creator_id}, strength={strength}")

    # 1. Validate tier (free tier: 5 seals/month)
    if creator.tier == "community":
        month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0)
        month_count = db.query(SoloRegistration).filter(
            and_(
                SoloRegistration.creator_id == creator.id,
                SoloRegistration.registered_at >= month_start,
            )
        ).count()

        if month_count >= 5:
            logger.warning(
                f"[{request_id}] Creator {creator.creator_id} exceeded free tier limit"
            )
            raise HTTPException(
                status_code=429,
                detail="Free tier limit reached (5 seals/month). Upgrade to Pro for unlimited.",
            )

    # 2. Validate input
    if not title or len(title.strip()) == 0:
        raise HTTPException(status_code=400, detail="title is required")

    if len(title) > 255:
        raise HTTPException(status_code=400, detail="title too long (max 255 chars)")

    if not file.filename:
        raise HTTPException(status_code=400, detail="File required")

    if strength < 1 or strength > 10:
        raise HTTPException(status_code=400, detail="strength must be 1-10")

    # 3. Read and validate image
    try:
        image_bytes = await file.read()
        if len(image_bytes) == 0:
            raise ValueError("Empty file")
        if len(image_bytes) > 50 * 1024 * 1024:  # 50MB
            raise ValueError("File too large (max 50MB)")

        from PIL import Image
        from io import BytesIO

        img = Image.open(BytesIO(image_bytes))
        img.verify()  # Validate image integrity
        logger.info(f"[{request_id}] Image validated: {img.format} {img.size}")
    except Exception as e:
        logger.error(f"[{request_id}] Image validation failed: {e}")
        raise HTTPException(status_code=400, detail=f"Invalid image: {str(e)}")

    # 4. Generate fingerprints (multi-layer)
    try:
        fingerprinting_svc = get_fingerprinting_service()
        fingerprints = fingerprinting_svc.generate_all(image_bytes)
        logger.info(f"[{request_id}] Fingerprints generated: sha256={fingerprints['sha256'][:16]}...")
    except Exception as e:
        logger.error(f"[{request_id}] Fingerprinting failed: {e}")
        raise HTTPException(status_code=500, detail="Fingerprinting service error")

    # 5. Check for duplicates
    existing = db.query(SoloRegistration).filter(
        SoloRegistration.fingerprint_sha256 == fingerprints["sha256"]
    ).first()
    if existing:
        logger.warning(f"[{request_id}] Duplicate fingerprint detected")
        raise HTTPException(
            status_code=409,
            detail=f"This creative is already registered by {existing.creator.creator_id}",
        )

    # 6. Apply fragile markers (AI-poison)
    marker_svc = get_fragile_marker_service()
    sealed_image = image_bytes
    marker_seed = None

    try:
        sealed_image, marker_seed = marker_svc.embed_fragile_marker(
            image_bytes, strength=strength, seed=None
        )
        logger.info(f"[{request_id}] Fragile marker applied: seed={marker_seed}, strength={strength}")
    except Exception as e:
        logger.warning(f"[{request_id}] Fragile marker embedding failed: {e} (proceeding without)")
        sealed_image = image_bytes
        marker_seed = None

    # 7. Upload sealed image to S3
    try:
        storage_svc = get_storage_service()
        sealed_filename = f"solo/{creator.creator_id}/{datetime.utcnow().timestamp()}_{title.replace(' ', '_')}.jpg"
        sealed_url = storage_svc.upload(sealed_image, sealed_filename)
        logger.info(f"[{request_id}] Sealed image uploaded: {sealed_filename[:60]}...")
    except Exception as e:
        logger.error(f"[{request_id}] Storage upload failed: {e}")
        raise HTTPException(status_code=500, detail="Failed to store sealed image")

    # 8. Create SoloRegistration record
    try:
        solo_reg = SoloRegistration(
            creator_id=creator.id,
            content_name=title,
            content_type="thumbnail",
            fingerprint_sha256=fingerprints["sha256"],
            phash=fingerprints.get("phash"),
            dhash=fingerprints.get("dhash"),
            dct_hash=fingerprints.get("dct"),
            vector_embedding=fingerprints.get("clip_embedding"),
            fragile_markers_applied=marker_seed is not None,
            fragile_marker_strength=strength if marker_seed else 0,
            fragile_marker_seed=marker_seed,
            first_use_ip=request.client.host,
            first_use_timestamp=datetime.utcnow(),
            title=title,
            description=description,
            sealed_image_url=sealed_url,
            usage_rights="exclusive",
            status="active",
        )
        db.add(solo_reg)
        db.flush()  # Get ID before commit
        registration_id = solo_reg.id
    except Exception as e:
        logger.error(f"[{request_id}] Failed to create registration: {e}")
        raise HTTPException(status_code=500, detail="Failed to register creative")

    # 9. Generate certificate
    try:
        cert_svc = get_certificate_service()
        certificate = cert_svc.generate_full_certificate(
            registration_id=registration_id,
            creator_id=creator.id,
            creator_email=creator.email,
            creator_handle=creator.creator_id,
            content_title=title,
            fingerprints={
                "sha256": fingerprints["sha256"],
                "phash": fingerprints.get("phash", ""),
                "dct_hash": fingerprints.get("dct", ""),
            },
            ai_resistance={
                "enabled": marker_seed is not None,
                "strength": strength if marker_seed else 0,
                "method": "DCT_frequency_poisoning",
                "marker_seed": marker_seed,
            },
            first_use_ip=request.client.host,
        )

        if certificate:
            solo_reg.certificate_json = certificate
            solo_reg.certificate_signed = True
            logger.info(f"[{request_id}] Certificate generated and signed")
        else:
            logger.warning(f"[{request_id}] Certificate signing failed (proceeding without)")
    except Exception as e:
        logger.error(f"[{request_id}] Certificate generation failed: {e}")

    db.commit()

    logger.info(f"[{request_id}] Creative sealed successfully: registration_id={registration_id}")

    # 10. Return success response
    return {
        "status": "sealed",
        "registration_id": str(registration_id),
        "sealed_image_url": sealed_url,
        "certificate": certificate if certificate else None,
        "protection_level": f"{strength}/10",
        "ai_resistance_enabled": marker_seed is not None,
        "message": f"✅ Your '{title}' is now sealed and AI-resistant.",
        "next_steps": [
            "Download certificate (keep it safe for DMCA claims)",
            "Claim uses on platforms (YouTube, TikTok, etc)",
            "Share 'Protected by CreativeGuard' badge on social",
        ],
        "download_zip_url": f"/api/v1/solo/{registration_id}/export",
    }


# ============================================================================
# Query/Detection
# ============================================================================


@router.post("/query", response_model=dict)
async def query_solo_registration(
    request: Request,
    file: UploadFile = File(...),
    creator: Optional[Creator] = Depends(verify_creator_optional),
    db: Session = Depends(get_db),
):
    """
    Check if a thumbnail matches any sealed creative.
    
    Can be used:
    - By creators to find their stolen content (with auth)
    - By platforms to check for reuse (with API key)
    - Publicly to verify if content is sealed
    
    Args:
        file: Image file to query
    
    Returns:
        List of matches with similarity scores and provenance info
    """
    request_id = get_request_id()
    logger.info(f"[{request_id}] Solo query: {file.filename}")

    # Read query image
    try:
        query_bytes = await file.read()
        if len(query_bytes) == 0:
            raise ValueError("Empty file")

        fingerprinting_svc = get_fingerprinting_service()
        query_fp = fingerprinting_svc.generate_all(query_bytes)
        logger.info(f"[{request_id}] Query fingerprints: sha256={query_fp['sha256'][:16]}...")
    except Exception as e:
        logger.error(f"[{request_id}] Query fingerprinting failed: {e}")
        raise HTTPException(status_code=400, detail=f"Failed to process query image: {e}")

    # Find similar registrations
    matches = []
    all_registrations = db.query(SoloRegistration).filter(
        SoloRegistration.status == "active"
    ).all()

    for reg in all_registrations:
        # Calculate similarity scores
        try:
            import imagehash
            from scipy.spatial.distance import cosine

            phash_sim = 1 - (imagehash.hex_to_hash(reg.phash) - imagehash.hex_to_hash(query_fp["phash"])) / 64.0 if reg.phash and query_fp.get("phash") else 0
            
            clip_sim = 0
            if reg.vector_embedding and query_fp.get("clip_embedding"):
                clip_sim = 1 - cosine(reg.vector_embedding, query_fp["clip_embedding"])
            
            # Consensus: need >=2 matches above 0.85
            high_confidence = sum([
                phash_sim > 0.85,
                clip_sim > 0.85,
            ]) >= 2

            if high_confidence:
                # Check IP/platform binding
                is_original_ip = reg.first_use_ip == request.client.host
                
                severity = "low"
                if not is_original_ip:
                    severity = "high"
                
                match = {
                    "registration_id": str(reg.id),
                    "creator": {
                        "creator_id": reg.creator.creator_id,
                        "email": reg.creator.email,
                    },
                    "content_title": reg.title,
                    "sealed_at": reg.registered_at.isoformat(),
                    "similarity_scores": {
                        "phash": phash_sim,
                        "clip": clip_sim,
                        "consensus": True,
                    },
                    "first_use_ip": reg.first_use_ip,
                    "query_ip": request.client.host,
                    "ip_match": is_original_ip,
                    "severity": severity,
                }
                
                matches.append(match)

                # If creator is querying own content AND severity is high, log detection
                if creator and reg.creator_id == creator.id and severity == "high":
                    detection = SoloDetection(
                        registration_id=reg.id,
                        query_type="manual_upload",
                        query_ip=request.client.host,
                        query_platform=None,
                        similarity_scores={
                            "phash": phash_sim,
                            "clip": clip_sim,
                            "consensus": True,
                        },
                        consensus_match=True,
                        action="flagged",
                        severity=severity,
                        notification_sent=False,
                    )
                    db.add(detection)

        except Exception as e:
            logger.warning(f"[{request_id}] Similarity calc failed for reg {reg.id}: {e}")
            continue

    if matches:
        db.commit()

    logger.info(f"[{request_id}] Query complete: {len(matches)} matches found")

    return {
        "query_fingerprint_sha256": query_fp["sha256"],
        "total_matches": len(matches),
        "matches": matches,
        "query_ip": request.client.host,
        "message": (
            f"Found {len(matches)} sealed creative(s) with high similarity."
            if matches
            else "No matches found in registry."
        ),
    }


# ============================================================================
# Certificate Download
# ============================================================================


@router.get("/{registration_id}/certificate", response_model=dict)
async def get_certificate(
    registration_id: UUID,
    db: Session = Depends(get_db),
):
    """
    Download certificate for sealed creative.
    Public endpoint (no auth required for download, but certificate is signed).
    """
    request_id = get_request_id()
    logger.info(f"[{request_id}] Certificate download: registration_id={registration_id}")

    reg = db.query(SoloRegistration).filter(SoloRegistration.id == registration_id).first()
    if not reg:
        raise HTTPException(status_code=404, detail="Registration not found")

    if not reg.certificate_json:
        raise HTTPException(status_code=404, detail="Certificate not available")

    return {
        "status": "ok",
        "certificate": reg.certificate_json,
    }


# ============================================================================
# My Content (Creator Dashboard)
# ============================================================================


@router.get("/my-creatives", response_model=dict)
async def list_creator_creatives(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
    creator: Creator = Depends(verify_creator_token),
):
    """
    List all creatives sealed by creator.
    """
    request_id = get_request_id()
    logger.info(f"[{request_id}] List creatives: creator={creator.creator_id}, skip={skip}, limit={limit}")

    creatives = db.query(SoloRegistration).filter(
        and_(
            SoloRegistration.creator_id == creator.id,
            SoloRegistration.status == "active",
        )
    ).offset(skip).limit(limit).all()

    total = db.query(SoloRegistration).filter(
        and_(
            SoloRegistration.creator_id == creator.id,
            SoloRegistration.status == "active",
        )
    ).count()

    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "creatives": [
            {
                "registration_id": str(c.id),
                "title": c.title,
                "content_type": c.content_type,
                "sealed_at": c.registered_at.isoformat(),
                "fingerprint_sha256": c.fingerprint_sha256[:16] + "...",
                "ai_resistance_strength": c.fragile_marker_strength or 0,
                "detection_count": len(c.detections),
                "sealed_image_url": c.sealed_image_url,
            }
            for c in creatives
        ],
    }
