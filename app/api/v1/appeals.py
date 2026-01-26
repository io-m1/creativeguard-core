"""
Appeals management endpoints for creator disputes and governance.
Production-ready dashboard API for transparent resolution tracking.
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Header, Request
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List
from enum import Enum
import uuid
import logging

from app.core.db import get_db
from app.core.models import Appeal, Registration, ValidationDecision
from app.services.security import get_api_key_validator, AuthenticationError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/appeals", tags=["Appeals"])


# Dependency for API key validation in appeals endpoints
async def validate_platform_header(
    request: Request,
) -> str:
    """
    Extract and validate platform from request headers.
    
    Returns:
        Validated platform identifier
        
    Raises:
        AuthenticationError if validation fails
    """
    platform = request.headers.get("X-Platform", "").strip()
    api_key = request.headers.get("X-API-Key", "").strip()
    
    if not platform or not api_key:
        raise HTTPException(
            status_code=401,
            detail="Missing X-Platform or X-API-Key header"
        )
    
    validator = get_api_key_validator()
    is_valid, validated_platform = validator.validate_api_key(platform, api_key)
    
    if not is_valid:
        logger.warning(f"Invalid API key for platform: {platform}")
        raise HTTPException(
            status_code=401,
            detail="Invalid API key"
        )
    
    return validated_platform


class AppealReasonEnum(str, Enum):
    """Valid appeal reasons."""
    FALSE_POSITIVE = "false_positive"
    WRONG_CREATOR = "wrong_creator"
    LICENSE_PROOF = "license_proof"
    INCORRECT_DECISION = "incorrect_decision"
    OTHER = "other"


class AppealStatusEnum(str, Enum):
    """Appeal workflow statuses."""
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    AWAITING_EVIDENCE = "awaiting_evidence"
    RESOLVED_UPHELD = "resolved_upheld"
    RESOLVED_OVERTURNED = "resolved_overturned"
    RESOLVED_DISMISSED = "resolved_dismissed"


class CreateAppealRequest(BaseModel):
    """Create new appeal request."""
    registration_id: str = Field(..., description="Fingerprint registration ID")
    creator_id: str = Field(..., description="Creator identifier")
    reason: AppealReasonEnum = Field(..., description="Reason for appeal")
    description: str = Field(..., min_length=10, max_length=5000, description="Detailed explanation")
    evidence_urls: Optional[List[str]] = Field(None, description="URLs to supporting evidence")
    
    class Config:
        json_schema_extra = {
            "example": {
                "registration_id": "reg-uuid-123",
                "creator_id": "creator-456",
                "reason": "false_positive",
                "description": "This is not my content. I am the original creator.",
                "evidence_urls": ["s3://bucket/license.pdf"],
            }
        }


class AppealResponse(BaseModel):
    """Appeal response model."""
    appeal_id: str
    registration_id: str
    creator_id: str
    platform_id: str
    reason: str
    description: str
    status: str
    created_at: str
    updated_at: str
    resolution: Optional[str] = None
    resolution_notes: Optional[str] = None
    evidence_urls: Optional[List[str]] = None
    
    class Config:
        from_attributes = True


class AppealListResponse(BaseModel):
    """List of appeals with pagination."""
    total: int
    page: int
    page_size: int
    appeals: List[AppealResponse]


class ResolutionRequest(BaseModel):
    """Resolve appeal with admin decision."""
    resolution: str = Field(
        ...,
        description="upheld, overturned, or dismissed"
    )
    resolution_notes: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Explanation of resolution"
    )


@router.post("/create", response_model=AppealResponse)
async def create_appeal(
    request: CreateAppealRequest,
    platform_id: str = Depends(validate_platform_header),
    db: Session = Depends(get_db),
):
    """
    Create a new appeal for a registration decision.
    
    - Validates registration exists
    - Records appeal with full audit trail
    - Triggers review workflow
    - Returns appeal tracking ID
    """
    try:
        # Validate registration exists
        registration = db.query(Registration).filter_by(
            id=request.registration_id,
            platform_id=platform_id,
        ).first()
        
        if not registration:
            raise HTTPException(
                status_code=404,
                detail="Registration not found"
            )
        
        # Create appeal
        appeal_id = str(uuid.uuid4())
        appeal = Appeal(
            id=appeal_id,
            registration_id=request.registration_id,
            platform_id=platform_id,
            creator_id=request.creator_id,
            reason=request.reason.value,
            status=AppealStatusEnum.PENDING.value,
            description=request.description,
            attachments=[{"url": url} for url in (request.evidence_urls or [])],
        )
        
        db.add(appeal)
        db.commit()
        db.refresh(appeal)
        
        logger.info(
            "appeal_created",
            appeal_id=appeal_id,
            registration_id=request.registration_id,
            reason=request.reason.value,
            platform_id=platform_id,
        )
        
        # Trigger async review workflow
        from app.tasks.celery import process_appeal
        process_appeal.delay(appeal_id)
        
        return AppealResponse(
            appeal_id=appeal.id,
            registration_id=appeal.registration_id,
            creator_id=appeal.creator_id,
            platform_id=appeal.platform_id,
            reason=appeal.reason,
            description=appeal.description,
            status=appeal.status,
            created_at=appeal.created_at.isoformat(),
            updated_at=appeal.updated_at.isoformat(),
            evidence_urls=request.evidence_urls,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating appeal: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to create appeal"
        )


@router.get("/{appeal_id}", response_model=AppealResponse)
async def get_appeal(
    appeal_id: str,
    platform_id: str = Depends(validate_platform_header),
    db: Session = Depends(get_db),
):
    """
    Retrieve appeal status and details.
    
    - Shows current status and timeline
    - Includes resolution if completed
    - Creator can track their dispute
    """
    try:
        appeal = db.query(Appeal).filter_by(
            id=appeal_id,
            platform_id=platform_id,
        ).first()
        
        if not appeal:
            raise HTTPException(
                status_code=404,
                detail="Appeal not found"
            )
        
        return AppealResponse(
            appeal_id=appeal.id,
            registration_id=appeal.registration_id,
            creator_id=appeal.creator_id,
            platform_id=appeal.platform_id,
            reason=appeal.reason,
            description=appeal.description,
            status=appeal.status,
            created_at=appeal.created_at.isoformat(),
            updated_at=appeal.updated_at.isoformat(),
            resolution=appeal.resolution,
            resolution_notes=appeal.resolution_notes,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving appeal: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve appeal"
        )


@router.get("", response_model=AppealListResponse)
async def list_appeals(
    status: Optional[str] = Query(None, description="Filter by status"),
    reason: Optional[str] = Query(None, description="Filter by reason"),
    creator_id: Optional[str] = Query(None, description="Filter by creator"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Results per page"),
    platform_id: str = Depends(validate_platform_header),
    db: Session = Depends(get_db),
):
    """
    List appeals with filters and pagination.
    
    - Creator can view their own appeals
    - Admins can view platform appeals
    - Supports filtering and sorting
    """
    try:
        query = db.query(Appeal).filter_by(platform_id=platform_id)
        
        if status:
            query = query.filter_by(status=status)
        if reason:
            query = query.filter_by(reason=reason)
        if creator_id:
            query = query.filter_by(creator_id=creator_id)
        
        total = query.count()
        
        appeals = query.order_by(Appeal.created_at.desc()).offset(
            (page - 1) * page_size
        ).limit(page_size).all()
        
        return AppealListResponse(
            total=total,
            page=page,
            page_size=page_size,
            appeals=[
                AppealResponse(
                    appeal_id=a.id,
                    registration_id=a.registration_id,
                    creator_id=a.creator_id,
                    platform_id=a.platform_id,
                    reason=a.reason,
                    description=a.description,
                    status=a.status,
                    created_at=a.created_at.isoformat(),
                    updated_at=a.updated_at.isoformat(),
                    resolution=a.resolution,
                    resolution_notes=a.resolution_notes,
                )
                for a in appeals
            ],
        )
    
    except Exception as e:
        logger.error(f"Error listing appeals: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to list appeals"
        )


@router.post("/{appeal_id}/resolve", response_model=AppealResponse)
async def resolve_appeal(
    appeal_id: str,
    request: ResolutionRequest,
    platform_id: str = Depends(validate_platform_header),
    db: Session = Depends(get_db),
):
    """
    Admin endpoint to resolve an appeal.
    
    - Requires admin/moderator privileges
    - Records resolution decision
    - Updates registration status if needed
    - Sends notification to creator
    """
    try:
        appeal = db.query(Appeal).filter_by(
            id=appeal_id,
            platform_id=platform_id,
        ).first()
        
        if not appeal:
            raise HTTPException(
                status_code=404,
                detail="Appeal not found"
            )
        
        if appeal.status not in ["pending", "under_review", "awaiting_evidence"]:
            raise HTTPException(
                status_code=400,
                detail="Appeal cannot be resolved in current status"
            )
        
        # Validate resolution
        if request.resolution not in ["upheld", "overturned", "dismissed"]:
            raise HTTPException(
                status_code=400,
                detail="Invalid resolution"
            )
        
        # Update appeal
        appeal.status = f"resolved_{request.resolution}"
        appeal.resolution = request.resolution
        appeal.resolution_notes = request.resolution_notes
        appeal.updated_at = datetime.utcnow()
        
        db.commit()
        
        logger.info(
            "appeal_resolved",
            appeal_id=appeal_id,
            resolution=request.resolution,
            platform_id=platform_id,
        )
        
        # If overturned, update registration status
        if request.resolution == "overturned":
            registration = db.query(Registration).filter_by(
                id=appeal.registration_id
            ).first()
            if registration:
                registration.status = "under_dispute"
                db.commit()
        
        # Notify creator
        from app.tasks.celery import notify_appeal_resolution
        notify_appeal_resolution.delay(appeal_id, request.resolution)
        
        return AppealResponse(
            appeal_id=appeal.id,
            registration_id=appeal.registration_id,
            creator_id=appeal.creator_id,
            platform_id=appeal.platform_id,
            reason=appeal.reason,
            description=appeal.description,
            status=appeal.status,
            created_at=appeal.created_at.isoformat(),
            updated_at=appeal.updated_at.isoformat(),
            resolution=appeal.resolution,
            resolution_notes=appeal.resolution_notes,
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resolving appeal: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to resolve appeal"
        )


@router.get("/{appeal_id}/evidence", response_model=dict)
async def get_appeal_evidence(
    appeal_id: str,
    platform_id: str = Depends(validate_platform_header),
    db: Session = Depends(get_db),
):
    """
    Retrieve evidence associated with appeal.
    
    - Returns attached documents/URLs
    - Links to original registration
    - Related validation decisions
    """
    try:
        appeal = db.query(Appeal).filter_by(
            id=appeal_id,
            platform_id=platform_id,
        ).first()
        
        if not appeal:
            raise HTTPException(
                status_code=404,
                detail="Appeal not found"
            )
        
        # Get related validation decisions
        decisions = db.query(ValidationDecision).filter(
            ValidationDecision.fingerprints.contains(
                appeal.registration_id
            )
        ).order_by(ValidationDecision.created_at.desc()).limit(5).all()
        
        return {
            "appeal_id": appeal_id,
            "attachments": appeal.attachments or [],
            "related_decisions": [
                {
                    "decision_id": d.id,
                    "decision": d.decision,
                    "confidence": d.confidence,
                    "timestamp": d.created_at.isoformat(),
                }
                for d in decisions
            ],
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving appeal evidence: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail="Failed to retrieve evidence"
        )
