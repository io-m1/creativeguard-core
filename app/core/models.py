"""
Database models for CreativeGuard using SQLAlchemy ORM.
Implements the PostgreSQL schema with proper indexes and constraints.
"""

from datetime import datetime
from typing import Optional
import uuid

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Index,
    Enum,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()


class Registration(Base):
    """
    Stores registered thumbnails with their fingerprints and metadata.
    Represents original content ownership claims.
    """

    __tablename__ = "registrations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Fingerprints - indexed for fast lookup
    fingerprint_sha256 = Column(String(64), unique=True, nullable=False, index=True)
    vector_embedding = Column(LargeBinary, nullable=True)  # Serialized embedding
    phash = Column(String(64), nullable=True, index=True)
    dhash = Column(String(64), nullable=True, index=True)
    dct_hash = Column(String(256), nullable=True)

    # Platform and user information (anonymized, platform-provided IDs only)
    platform = Column(String(50), nullable=False, index=True)  # youtube, tiktok, etc
    uploader_platform_id = Column(String(255), nullable=False)  # Opaque platform ID
    video_id = Column(String(255), nullable=True, index=True)
    channel_id = Column(String(255), nullable=True)

    # Licensing and usage
    license_type = Column(String(50), default="single-use", nullable=False)
    # single-use: One video only
    # series: Multiple videos in same series/playlist
    # brand: Unlimited use for brand/creator
    usage_count = Column(Integer, default=1)
    max_usage = Column(Integer, nullable=True)  # None = unlimited

    # Status and timestamps
    status = Column(String(50), default="active", nullable=False, index=True)
    # active, disputed, revoked, expired
    registered_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=True)

    # Metadata
    title = Column(String(500), nullable=True)
    description = Column(Text, nullable=True)
    custom_metadata = Column(JSON, nullable=True)  # Flexible metadata storage

    # Relationships
    decisions = relationship("DecisionAudit", back_populates="registration")
    appeals = relationship("Appeal", back_populates="registration")

    __table_args__ = (
        Index("idx_registration_platform_uploader", "platform", "uploader_platform_id"),
        Index("idx_registration_status_created", "status", "registered_at"),
    )


class DecisionAudit(Base):
    """
    Immutable audit log of all validation decisions.
    Ensures complete traceability for compliance and debugging.
    """

    __tablename__ = "decisions_audit"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Reference to registration (nullable if decision is ALLOW/NEW)
    registration_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("registrations.id"),
        nullable=True,
        index=True,
    )

    # Decision information
    action = Column(String(50), nullable=False, index=True)  # ALLOW, WARN, BLOCK, REVIEW
    confidence = Column(Float, nullable=False)  # 0.0 to 1.0
    similarity_scores = Column(JSON, nullable=True)
    # {
    #   "exact": bool,
    #   "perceptual": float,
    #   "structural": float,
    #   "semantic": float,
    #   "overall": float
    # }

    # Request context
    platform = Column(String(50), nullable=False, index=True)
    uploader_platform_id = Column(String(255), nullable=True)
    video_id = Column(String(255), nullable=True)
    platform_policy_version = Column(Integer, nullable=True)

    # Client information (anonymized)
    ip_hash = Column(String(64), nullable=True)  # SHA256 hash of IP
    request_id = Column(String(64), nullable=True, index=True)  # Correlation ID

    # Timestamps and audit
    decision_timestamp = Column(
        DateTime(timezone=True), default=func.now(), nullable=False, index=True
    )
    processed_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_by = Column(String(255), nullable=True)  # Human reviewer if applicable

    # Evidence
    evidence_metadata = Column(JSON, nullable=True)
    error_details = Column(Text, nullable=True)  # If action is REVIEW due to error

    # Relationship
    registration = relationship("Registration", back_populates="decisions")

    __table_args__ = (
        Index("idx_decision_platform_timestamp", "platform", "decision_timestamp"),
        Index("idx_decision_action_timestamp", "action", "decision_timestamp"),
    )


class Appeal(Base):
    """
    Handles disputes and false positive reviews from creators.
    Supports two-tiered review: ML-assisted + human.
    """

    __tablename__ = "appeals"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Reference to original registration
    registration_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("registrations.id"),
        nullable=False,
        index=True,
    )

    # Appeal metadata
    platform = Column(String(50), nullable=False, index=True)
    uploader_platform_id = Column(String(255), nullable=False)
    appeal_reason = Column(String(50), nullable=False)
    # false_positive, license_dispute, unclear_evidence, other

    description = Column(Text, nullable=True)
    supporting_evidence = Column(JSON, nullable=True)  # URLs, hashes, etc

    # Status and review
    status = Column(String(50), default="pending", nullable=False, index=True)
    # pending, ml_review_in_progress, human_review_in_progress, resolved, rejected
    priority = Column(String(20), default="normal")  # low, normal, high
    ml_score = Column(Float, nullable=True)  # ML confidence for auto-resolution

    # Resolution
    resolution = Column(String(50), nullable=True)  # upheld, reversed, partial
    resolution_reason = Column(Text, nullable=True)
    resolved_by = Column(String(255), nullable=True)  # Human reviewer

    # Timestamps
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    resolved_at = Column(DateTime(timezone=True), nullable=True)

    # Relationship
    registration = relationship("Registration", back_populates="appeals")

    __table_args__ = (Index("idx_appeal_status_created", "status", "created_at"),)


class PlatformPolicy(Base):
    """
    Configurable enforcement policies per platform partner.
    Allows dynamic threshold tuning without code changes.
    """

    __tablename__ = "platform_policies"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Platform identification
    platform = Column(String(50), unique=True, nullable=False, index=True)

    # Policy version (for audit trail)
    version = Column(Integer, default=1, nullable=False)

    # Threshold configuration
    block_threshold = Column(Float, default=0.95, nullable=False)
    warn_threshold = Column(Float, default=0.85, nullable=False)
    allow_threshold = Column(Float, default=0.70, nullable=False)

    # Enforcement mode
    enforcement_mode = Column(
        String(50), default="soft", nullable=False
    )  # soft, standard, strict
    enable_semantic_similarity = Column(String, default=True)
    enable_appeals = Column(String, default=True)

    # Rate limiting per platform
    rate_limit_requests_per_minute = Column(Integer, default=1000)
    rate_limit_burst_multiplier = Column(Float, default=1.5)

    # Whitelist/blacklist
    whitelisted_uploaders = Column(JSON, nullable=True)  # List of trusted uploader IDs
    blacklisted_uploaders = Column(JSON, nullable=True)  # Suspicious uploaders

    # License restrictions
    allowed_license_types = Column(JSON, nullable=True)  # ["single-use", "series"]
    auto_approve_series = Column(String, default=False)

    # Metadata
    description = Column(Text, nullable=True)
    contact_email = Column(String(255), nullable=True)
    custom_metadata = Column(JSON, nullable=True)

    # Audit
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    updated_by = Column(String(255), nullable=True)

    __table_args__ = (Index("idx_policy_platform_version", "platform", "version"),)


class ValidationCache(Base):
    """
    Cache layer for frequent validation queries.
    TTL managed by application logic, periodic cleanup via Celery.
    """

    __tablename__ = "validation_cache"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Cache key
    fingerprint_sha256 = Column(String(64), unique=True, nullable=False, index=True)

    # Cached result
    last_match_registration_id = Column(
        PG_UUID(as_uuid=True),
        ForeignKey("registrations.id"),
        nullable=True,
    )
    last_decision_action = Column(String(50), nullable=True)
    last_decision_confidence = Column(Float, nullable=True)

    # Metadata
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    accessed_at = Column(DateTime(timezone=True), default=func.now())
    expires_at = Column(DateTime(timezone=True), nullable=False)
    hit_count = Column(Integer, default=1)

    __table_args__ = (
        Index("idx_cache_expires", "expires_at"),
        Index("idx_cache_accessed", "accessed_at"),
    )
