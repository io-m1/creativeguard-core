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


# ============================================================================
# SOLO MODE MODELS (Creator Self-Service Signing & Sealing)
# ============================================================================


class Creator(Base):
    """
    Individual creator account for Solo Mode.
    Handles authentication, tier management, and first-use provenance tracking.
    """

    __tablename__ = "creators"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Authentication
    email = Column(String(255), unique=True, nullable=False, index=True)
    creator_id = Column(
        String(100), unique=True, nullable=False, index=True
    )  # Handle/slug
    password_hash = Column(String(255), nullable=False)

    # Tier & Subscription
    tier = Column(String(50), default="community", nullable=False)  # community, pro, enterprise
    subscription_status = Column(
        String(50), default="free", nullable=False
    )  # free, pro, enterprise, trial
    subscription_expires_at = Column(DateTime(timezone=True), nullable=True)

    # Pro features enabled (JSON for flexibility)
    pro_features_enabled = Column(
        JSON,
        nullable=True,
        default={
            "unlimited_seals": False,
            "api_access": False,
            "webhook_notifications": False,
            "priority_support": False,
        },
    )

    # First-use provenance (critical for enforcement)
    first_registration_ip = Column(String(45), nullable=True)  # IPv4/IPv6
    first_registration_geoip = Column(String(2), nullable=True)  # Country code (ISO-2)
    first_registration_timestamp = Column(DateTime(timezone=True), default=func.now())

    # Creator profile
    display_name = Column(String(255), nullable=True)
    bio = Column(Text, nullable=True)
    profile_image_url = Column(String(512), nullable=True)

    # Verification
    email_verified = Column(String, default=False)
    verified_at = Column(DateTime(timezone=True), nullable=True)

    # Audit
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    last_login = Column(DateTime(timezone=True), nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)  # Soft delete

    # Relationships
    solo_registrations = relationship("SoloRegistration", back_populates="creator")

    __table_args__ = (
        Index("idx_creator_email_verified", "email", "email_verified"),
        Index("idx_creator_tier_subscription", "tier", "subscription_status"),
    )


class SoloRegistration(Base):
    """
    Creator self-sealed content (thumbnails, designs, artwork).
    Core table for Solo Mode: stores sealed fingerprints + AI-resistance markers.
    """

    __tablename__ = "solo_registrations"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    creator_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("creators.id"), nullable=False, index=True
    )

    # Content metadata
    content_name = Column(String(255), nullable=False)
    content_type = Column(
        String(50), nullable=False, default="thumbnail"
    )  # thumbnail, design, artwork, logo
    description = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True)  # ["gaming", "thumbnail", "branding"]

    # Fingerprints (multi-layer, same as Registration model)
    fingerprint_sha256 = Column(String(64), unique=True, nullable=False, index=True)
    vector_embedding = Column(LargeBinary, nullable=True)
    phash = Column(String(64), nullable=True, index=True)
    dhash = Column(String(64), nullable=True)
    dct_hash = Column(String(256), nullable=True)

    # AI-RESISTANCE: Fragile markers embedded in sealed image
    fragile_markers_applied = Column(String, default=False)
    fragile_marker_strength = Column(
        Integer, nullable=True
    )  # 1-10 scale (higher = more disruptive to AI)
    fragile_marker_seed = Column(
        String(64), nullable=True
    )  # For reproducibility & verification

    # First-use provenance binding (critical for detecting reuse)
    first_use_ip = Column(String(45), nullable=False)  # IP at seal time
    first_use_platform = Column(String(50), nullable=True)  # youtube, tiktok, etc (if claimed)
    first_use_platform_id = Column(
        String(255), nullable=True
    )  # channel_id, creator_handle, etc
    first_use_timestamp = Column(DateTime(timezone=True), default=func.now())

    # Platform bindings (allows claiming uses on multiple platforms)
    platform_bindings = Column(
        JSON, nullable=True
    )  # {youtube: {channel_id: "...", claimed_at: "...", claim_ip: "..."}}

    # Certificate (cryptographic proof)
    certificate_signed = Column(String, default=False)
    certificate_json = Column(
        JSON, nullable=True
    )  # {registration_id, fingerprint, ai_resistance, signature, ...}
    certificate_signature_b64 = Column(String, nullable=True)  # ES256 signature

    # Storage
    sealed_image_url = Column(String(512), nullable=True)  # S3 or CDN URL
    sealed_image_hash = Column(String(64), nullable=True)  # SHA256 of sealed image

    # Licensing & usage rights
    usage_rights = Column(
        String(100), default="exclusive", nullable=False
    )  # exclusive, portfolio, derivative-ok
    usage_count = Column(Integer, default=0)  # Track legitimate platform uses

    # Status
    status = Column(
        String(50), default="active", nullable=False, index=True
    )  # active, disputed, deleted
    disputed_at = Column(DateTime(timezone=True), nullable=True)
    dispute_reason = Column(Text, nullable=True)

    # Audit
    registered_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)  # Soft delete

    # Relationships
    creator = relationship("Creator", back_populates="solo_registrations")
    detections = relationship("SoloDetection", back_populates="registration")

    __table_args__ = (
        Index("idx_solo_creator_status", "creator_id", "status"),
        Index("idx_solo_fingerprint_sha256", "fingerprint_sha256"),
        Index("idx_solo_platform_binding", "first_use_platform", "first_use_platform_id"),
        Index("idx_solo_registered_at", "registered_at"),
    )


class SoloDetection(Base):
    """
    Track all queries & detections against solo registrations.
    Powers notifications, analytics, and reuse enforcement.
    """

    __tablename__ = "solo_detections"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    registration_id = Column(
        PG_UUID(as_uuid=True), ForeignKey("solo_registrations.id"), nullable=False, index=True
    )

    # Query context
    query_type = Column(
        String(50), nullable=False
    )  # manual_upload, platform_passive, platform_active
    query_ip = Column(String(45), nullable=True)  # IP performing query
    query_geoip = Column(String(2), nullable=True)  # Country code

    # Platform context (if from platform enforcement)
    query_platform = Column(String(50), nullable=True)  # youtube, tiktok, etc
    query_platform_id = Column(String(255), nullable=True)  # channel_id, creator_handle
    query_uploader_id = Column(String(255), nullable=True)  # Who uploaded the queried content

    # Match results
    similarity_scores = Column(
        JSON, nullable=True
    )  # {phash: 0.95, clip: 0.88, dct: 0.92, consensus: true}
    consensus_match = Column(String, default=False)  # >=2 layers match above threshold

    # AI-Resistance validation (if markers applied)
    marker_integrity = Column(
        String, nullable=True
    )  # pass, degraded, failed (did fragile markers survive?)
    marker_correlation = Column(
        Float, nullable=True
    )  # 0.0-1.0 (strength of marker correlation)

    # Detection timing
    detected_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    detected_timestamp = Column(DateTime(timezone=True), nullable=True)

    # Action taken
    action = Column(
        String(50), nullable=False
    )  # flagged, warned, notified_creator, blocked
    severity = Column(String(20), default="low")  # low, medium, high
    severity_reason = Column(
        Text, nullable=True
    )  # Why it's high? (different IP + platform, etc)

    # Creator notification
    notification_sent = Column(String, default=False)
    notification_sent_at = Column(DateTime(timezone=True), nullable=True)
    notification_read = Column(String, default=False)
    notification_read_at = Column(DateTime(timezone=True), nullable=True)

    # Dispute (if creator contests)
    disputed = Column(String, default=False)
    disputed_at = Column(DateTime(timezone=True), nullable=True)
    dispute_reason = Column(Text, nullable=True)

    # Audit
    created_at = Column(DateTime(timezone=True), default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=func.now(), onupdate=func.now())

    # Relationships
    registration = relationship("SoloRegistration", back_populates="detections")

    __table_args__ = (
        Index("idx_solo_detection_registration", "registration_id"),
        Index("idx_solo_detection_detected_at", "detected_at"),
        Index("idx_solo_detection_action", "action"),
        Index("idx_solo_detection_severity", "severity"),
    )
