"""
Pydantic schemas for API request/response validation.
Implements strict input validation with allowlists.
"""

from datetime import datetime
from typing import Optional
from uuid import UUID
import base64

from pydantic import BaseModel, Field, validator, field_validator, ConfigDict


class ThumbnailBase(BaseModel):
    """Base schema for thumbnail data."""

    # Use base64-encoded bytes to avoid binary transfer issues
    thumbnail_bytes: str = Field(
        ...,
        description="Base64-encoded thumbnail image bytes",
    )
    mime_type: str = Field(
        ...,
        description="MIME type of thumbnail (image/jpeg, image/png, image/webp)",
    )
    size_bytes: int = Field(
        ...,
        description="Size of thumbnail in bytes",
    )

    @field_validator("mime_type")
    @classmethod
    def validate_mime_type(cls, v: str) -> str:
        """Allowlist check for MIME types."""
        allowed = ["image/jpeg", "image/png", "image/webp"]
        if v not in allowed:
            raise ValueError(
                f"Unsupported MIME type: {v}. Allowed: {', '.join(allowed)}"
            )
        return v

    @field_validator("size_bytes")
    @classmethod
    def validate_size(cls, v: int) -> int:
        """Enforce max thumbnail size."""
        max_bytes = 10 * 1024 * 1024  # 10MB
        if v > max_bytes:
            raise ValueError(
                f"Thumbnail too large: {v} bytes. Max: {max_bytes} bytes"
            )
        if v < 1024:  # Minimum 1KB
            raise ValueError(f"Thumbnail too small: {v} bytes. Min: 1024 bytes")
        return v

    @field_validator("thumbnail_bytes")
    @classmethod
    def validate_base64(cls, v: str) -> str:
        """Ensure valid base64 encoding with strict validation."""
        try:
            # Strict validation: reject malformed base64
            decoded = base64.b64decode(v, validate=True)
            
            # Cap decoded size (prevent decompression bombs)
            max_decoded_bytes = 15 * 1024 * 1024  # 15MB decoded max
            if len(decoded) > max_decoded_bytes:
                raise ValueError(
                    f"Decoded payload too large: {len(decoded)} bytes. "
                    f"Max: {max_decoded_bytes} bytes"
                )
            
            # Perform MIME magic byte validation
            cls._validate_mime_magic_bytes(decoded)
            
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"Invalid base64 encoding: {e}")
        return v
    
    @staticmethod
    def _validate_mime_magic_bytes(data: bytes) -> None:
        """Validate MIME type via magic bytes to prevent polyglots."""
        if len(data) < 3:
            raise ValueError("Thumbnail too small for magic byte validation")
        
        # JPEG: FF D8 FF
        # PNG: 89 50 4E 47
        # WebP: 52 49 46 46 (RIFF) + ... 57 45 42 50 (WEBP at offset 8)
        # GIF: 47 49 46 (GIF)
        
        # Check JPEG
        if data[:3] == b'\xff\xd8\xff':
            return
        
        # Check PNG
        if data[:3] == b'\x89PN':
            return
        
        # Check GIF
        if data[:3] == b'GIF':
            return
        
        # Check WebP (RIFF + WEBP at offset 8)
        if len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WEBP':
            return
        
        magic_bytes = data[:4]
        raise ValueError(
            f"Invalid or unrecognized image format. "
            f"Magic bytes: {magic_bytes.hex()}. "
            f"Expected JPEG, PNG, WebP, or GIF."
        )


class ValidateRequest(ThumbnailBase):
    """Request schema for POST /validate endpoint."""

    platform: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Platform identifier (youtube, tiktok, etc)",
    )
    uploader_platform_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Platform-provided opaque uploader ID",
    )
    video_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Video ID on the platform",
    )
    request_id: Optional[str] = Field(
        None,
        max_length=64,
        description="Optional request correlation ID",
    )
    metadata: Optional[dict] = Field(
        None,
        description="Optional metadata (title, description, etc)",
    )

    model_config = ConfigDict(str_strip_whitespace=True)


class RegisterRequest(ThumbnailBase):
    """Request schema for POST /register endpoint."""

    platform: str = Field(
        ...,
        min_length=1,
        max_length=50,
        description="Platform identifier",
    )
    uploader_platform_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Platform-provided opaque uploader ID",
    )
    video_id: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Video ID on the platform",
    )
    license_type: str = Field(
        "single-use",
        description="License type: single-use, series, or brand",
    )
    title: Optional[str] = Field(
        None,
        max_length=500,
        description="Content title",
    )
    description: Optional[str] = Field(
        None,
        description="Content description",
    )

    @field_validator("license_type")
    @classmethod
    def validate_license_type(cls, v: str) -> str:
        """Allowlist check for license types."""
        allowed = ["single-use", "series", "brand"]
        if v not in allowed:
            raise ValueError(
                f"Invalid license type: {v}. Allowed: {', '.join(allowed)}"
            )
        return v

    model_config = ConfigDict(str_strip_whitespace=True)


# Response schemas

class SimilarityScores(BaseModel):
    """Similarity scores from multi-layer fingerprinting."""

    exact: bool = Field(description="Exact SHA256 match")
    perceptual: float = Field(description="Perceptual hash similarity (0-1)")
    structural: float = Field(description="Structural similarity (0-1)")
    semantic: float = Field(description="Semantic similarity (0-1)")
    overall: float = Field(description="Overall composite score (0-1)")


class ValidateResponse(BaseModel):
    """Response schema for POST /validate endpoint."""

    action: str = Field(
        description="Decision action: ALLOW, WARN, BLOCK, or REVIEW"
    )
    confidence: float = Field(
        description="Confidence score (0-1)"
    )
    matched_registration_id: Optional[UUID] = Field(
        None,
        description="UUID of matched registration (if any)",
    )
    similarity_scores: Optional[SimilarityScores] = Field(
        None,
        description="Breakdown of similarity scores",
    )
    evidence: dict = Field(
        description="Evidence supporting the decision",
    )
    request_id: Optional[str] = Field(
        None,
        description="Request correlation ID",
    )
    timestamp: datetime = Field(
        description="Timestamp of decision",
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "action": "BLOCK",
            "confidence": 0.98,
            "matched_registration_id": "550e8400-e29b-41d4-a716-446655440000",
            "similarity_scores": {
                "exact": True,
                "perceptual": 0.99,
                "structural": 0.96,
                "semantic": 0.97,
                "overall": 0.98
            },
            "evidence": {
                "match_type": "exact_hash_match",
                "platform": "youtube",
                "uploader_platform_id": "UC_x5XG1OV2P6uZZ5FSM9Ttw"
            },
            "request_id": "req_abc123",
            "timestamp": "2024-01-26T10:30:00Z"
        }
    })


class RegistrationResponse(BaseModel):
    """Response schema for POST /register endpoint."""

    registration_id: UUID = Field(
        description="UUID of created registration",
    )
    fingerprint_sha256: str = Field(
        description="SHA256 fingerprint of thumbnail",
    )
    platform: str = Field(description="Platform identifier")
    video_id: str = Field(description="Video ID")
    license_type: str = Field(description="License type")
    status: str = Field(
        default="active",
        description="Registration status",
    )
    registered_at: datetime = Field(
        description="Registration timestamp",
    )
    storage_url: str = Field(
        description="Signed URL for accessing thumbnail (1-hour expiry)",
    )

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "registration_id": "550e8400-e29b-41d4-a716-446655440000",
            "fingerprint_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            "platform": "youtube",
            "video_id": "dQw4w9WgXcQ",
            "license_type": "single-use",
            "status": "active",
            "registered_at": "2024-01-26T10:30:00Z",
            "storage_url": "https://s3.amazonaws.com/creativeguard-thumbnails/..."
        }
    })


class ErrorResponse(BaseModel):
    """Standard error response schema."""

    error: str = Field(description="Error code")
    detail: str = Field(description="Human-readable error message")
    request_id: Optional[str] = Field(
        None,
        description="Request correlation ID for debugging",
    )
    timestamp: datetime = Field(description="Timestamp of error")

    model_config = ConfigDict(json_schema_extra={
        "example": {
            "error": "VALIDATION_ERROR",
            "detail": "Invalid MIME type: image/gif. Allowed: image/jpeg, image/png, image/webp",
            "request_id": "req_abc123",
            "timestamp": "2024-01-26T10:30:00Z"
        }
    })


class HealthCheckResponse(BaseModel):
    """Health check response schema."""

    status: str = Field(description="System status: active or degraded")
    system: str = Field(description="System name")
    timestamp: datetime = Field(description="Health check timestamp")
    database: str = Field(description="Database connection status")
    cache: str = Field(description="Cache connection status")
    services: dict = Field(description="Status of individual services")
