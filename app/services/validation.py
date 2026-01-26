"""
Validation service: core business logic for thumbnail validation.
Orchestrates fingerprinting, database queries, and decision-making.
"""

import base64
import logging
from datetime import datetime
from typing import Optional, Tuple
import hashlib

import redis
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger, get_metrics_collector
from app.core.models import Registration, DecisionAudit, ValidationCache, PlatformPolicy
from app.schemas.validation import SimilarityScores
from app.services.fingerprinting import get_fingerprinting_service

logger = get_logger(__name__)
metrics = get_metrics_collector()


class ValidationService:
    """
    Core validation engine.
    Orchestrates fingerprinting, caching, and decision logic.
    """

    def __init__(self, db: Session):
        """Initialize validation service."""
        self.db = db
        self.fingerprinting = get_fingerprinting_service()
        self.settings = settings.validation
        self.redis_settings = settings.redis
        self._redis_client: Optional[redis.Redis] = None

    @property
    def redis_client(self) -> redis.Redis:
        """Lazy-initialize Redis for caching."""
        if self._redis_client is None:
            self._redis_client = redis.from_url(self.redis_settings.url)
        return self._redis_client

    async def validate_thumbnail(
        self,
        thumbnail_bytes: bytes,
        platform: str,
        uploader_platform_id: str,
        video_id: str,
        request_id: str,
        ip_hash: str,
    ) -> Tuple[str, float, Optional[dict], Optional[str]]:
        """
        Validate thumbnail against registered inventory.

        Args:
            thumbnail_bytes: Base64-encoded thumbnail bytes
            platform: Platform identifier
            uploader_platform_id: Platform-provided uploader ID
            video_id: Video ID
            request_id: Request correlation ID
            ip_hash: Hashed client IP

        Returns:
            (action, confidence, evidence, matched_registration_id)
        """
        start_time = datetime.utcnow()

        try:
            # Decode base64 if needed
            if isinstance(thumbnail_bytes, str):
                thumbnail_bytes = base64.b64decode(thumbnail_bytes)

            # Step 1: Generate fingerprint
            logger.debug("Generating fingerprint", request_id=request_id)
            fingerprint = self.fingerprinting.generate_fingerprint(
                thumbnail_bytes
            )
            sha256 = fingerprint["sha256"]

            # Step 2: Check exact cache (Redis)
            cache_result = self._check_cache(sha256)
            if cache_result:
                logger.info(
                    "Cache hit for exact match",
                    request_id=request_id,
                    sha256=sha256,
                )
                metrics.record_cache_hit()
                action, confidence, evidence, reg_id = cache_result
                self._record_decision(
                    action, confidence, platform, uploader_platform_id,
                    video_id, request_id, ip_hash, reg_id, {"cache_hit": True}
                )
                return action, confidence, evidence, reg_id

            metrics.record_cache_miss()

            # Step 3: Database lookup for exact match
            logger.debug("Querying database for exact match", sha256=sha256)
            exact_match = self.db.query(Registration).filter(
                Registration.fingerprint_sha256 == sha256
            ).first()

            if exact_match:
                logger.info("Exact SHA256 match found in database", sha256=sha256)
                action = "BLOCK"
                confidence = 1.0
                evidence = {
                    "match_type": "exact_hash_match",
                    "registration_id": str(exact_match.id),
                    "license_type": exact_match.license_type,
                }
                self._record_decision(
                    action, confidence, platform, uploader_platform_id,
                    video_id, request_id, ip_hash, exact_match.id, evidence
                )
                self._cache_result(sha256, action, confidence, exact_match.id)
                return action, confidence, evidence, str(exact_match.id)

            # Step 4: Similarity search (perceptual + semantic)
            logger.debug("Performing similarity search", sha256=sha256)
            similar_matches = self._find_similar_registrations(
                fingerprint, platform, uploader_platform_id
            )

            if similar_matches:
                # Use best match
                best_match, similarity_scores = similar_matches[0]
                action = self._determine_action(
                    similarity_scores, platform
                )
                confidence = similarity_scores["overall"]

                evidence = {
                    "match_type": "perceptual_match",
                    "registration_id": str(best_match.id),
                    "similarity_scores": similarity_scores,
                    "license_type": best_match.license_type,
                }

                logger.info(
                    f"Validation result: {action}",
                    request_id=request_id,
                    confidence=confidence,
                    action=action,
                )

                self._record_decision(
                    action, confidence, platform, uploader_platform_id,
                    video_id, request_id, ip_hash, best_match.id,
                    evidence
                )
                return action, confidence, evidence, str(best_match.id)

            # Step 5: No match found (new content)
            logger.info("No match found - allowing new content", sha256=sha256)
            action = "ALLOW"
            confidence = 0.0
            evidence = {
                "match_type": "no_match",
                "message": "No similar registered content found",
            }

            self._record_decision(
                action, confidence, platform, uploader_platform_id,
                video_id, request_id, ip_hash, None, evidence
            )

            return action, confidence, evidence, None

        except Exception as e:
            logger.exception("Validation error", request_id=request_id, exc_info=True)
            # Fail-safe: default action on error
            action = self.settings.default_action_on_error
            confidence = 0.0
            evidence = {
                "match_type": "error",
                "error_message": str(e),
                "action_reason": "internal_error",
            }

            self._record_decision(
                action, confidence, platform, uploader_platform_id,
                video_id, request_id, ip_hash, None, evidence
            )

            return action, confidence, evidence, None

    def _check_cache(self, sha256: str) -> Optional[Tuple]:
        """
        Check Redis cache for recent validation.

        Returns:
            (action, confidence, evidence, registration_id) or None
        """
        try:
            cache_key = f"validation:{sha256}"
            cached = self.redis_client.get(cache_key)

            if cached:
                import json
                data = json.loads(cached)
                return (
                    data["action"],
                    data["confidence"],
                    data["evidence"],
                    data["registration_id"],
                )
        except Exception as e:
            logger.warning(f"Cache retrieval error: {e}")

        return None

    def _cache_result(
        self, sha256: str, action: str, confidence: float,
        registration_id: Optional[str]
    ) -> None:
        """Cache validation result in Redis."""
        try:
            import json
            cache_key = f"validation:{sha256}"
            data = {
                "action": action,
                "confidence": confidence,
                "registration_id": str(registration_id) if registration_id else None,
                "evidence": {},
            }
            self.redis_client.setex(
                cache_key,
                self.redis_settings.ttl_validation_cache,
                json.dumps(data),
            )
        except Exception as e:
            logger.warning(f"Cache write error: {e}")

    def _find_similar_registrations(
        self, fingerprint: dict, platform: str, uploader_platform_id: str
    ) -> list:
        """
        Find registrations similar to provided fingerprint.
        Implements perceptual + semantic similarity search.

        Returns:
            List of (registration, similarity_scores) tuples, sorted by score
        """
        try:
            # Query all active registrations (in production: use vector DB)
            all_registrations = self.db.query(Registration).filter(
                Registration.status == "active"
            ).limit(self.settings.similarity_search_limit).all()

            matches = []

            for registration in all_registrations:
                # Skip if same uploader (legitimate reuse)
                if registration.uploader_platform_id == uploader_platform_id:
                    continue

                # Reconstruct stored fingerprint
                stored_fp = {
                    "sha256": registration.fingerprint_sha256,
                    "phash": registration.phash,
                    "dhash": registration.dhash,
                    "dct_hash": registration.custom_metadata.get("dct_hash") if registration.custom_metadata else None,
                    "clip_embedding": None,  # Load from vector DB in production
                }

                # Compute similarity
                similarity = self.fingerprinting.compute_similarity(
                    fingerprint, stored_fp
                )

                # Filter by minimum threshold
                if similarity["overall"] > 0.70:  # Configurable
                    matches.append((registration, similarity))

            # Sort by score descending
            matches.sort(key=lambda x: x[1]["overall"], reverse=True)

            return matches

        except Exception as e:
            logger.error(f"Error in similarity search: {e}", exc_info=True)
            return []

    def _determine_action(
        self, similarity_scores: dict, platform: str
    ) -> str:
        """
        Determine validation action based on similarity and platform policy.
        
        PHASE 1.5 HARDENING: Add threshold randomization to prevent
        adversarial threshold enumeration via binary search.

        Returns:
            Action string: ALLOW, WARN, BLOCK, or REVIEW
        """
        import random
        
        overall_score = similarity_scores["overall"]

        # Load platform policy
        policy = self.db.query(PlatformPolicy).filter(
            PlatformPolicy.platform == platform
        ).first()

        if not policy:
            # Default thresholds
            block_threshold = 0.95
            warn_threshold = 0.85
        else:
            block_threshold = policy.block_threshold
            warn_threshold = policy.warn_threshold

        # ✅ HARDENING: Add random noise to thresholds (±5%)
        # Prevents attackers from binary-searching exact thresholds
        threshold_noise = random.uniform(-0.05, 0.05)
        block_threshold_noisy = max(0.0, min(1.0, block_threshold + threshold_noise))
        warn_threshold_noisy = max(0.0, min(1.0, warn_threshold + threshold_noise))
        
        logger.debug(
            "Threshold randomization applied",
            block_threshold_base=block_threshold,
            block_threshold_noisy=block_threshold_noisy,
            noise=threshold_noise,
        )

        # Verify consensus for blocking decisions
        if overall_score > block_threshold_noisy:
            if self.fingerprinting.verify_consensus(
                similarity_scores, "BLOCK"
            ):
                return "BLOCK"
            else:
                # Insufficient consensus - escalate to review
                return "REVIEW"

        if overall_score > warn_threshold_noisy:
            return "WARN"

        return "ALLOW"

    def _record_decision(
        self,
        action: str,
        confidence: float,
        platform: str,
        uploader_platform_id: str,
        video_id: str,
        request_id: str,
        ip_hash: str,
        registration_id: Optional[str],
        evidence: dict,
    ) -> None:
        """Record decision to audit log."""
        try:
            decision = DecisionAudit(
                action=action,
                confidence=confidence,
                similarity_scores=evidence.get("similarity_scores", {}),
                platform=platform,
                uploader_platform_id=uploader_platform_id,
                video_id=video_id,
                registration_id=registration_id,
                request_id=request_id,
                ip_hash=ip_hash,
                evidence_metadata=evidence,
            )

            self.db.add(decision)
            self.db.commit()

            logger.info(f"Decision recorded: {action}", request_id=request_id)

        except Exception as e:
            logger.error(f"Error recording decision: {e}", exc_info=True)
            self.db.rollback()

    def detect_variant_flooding(
        self, platform: str, uploader_platform_id: str
    ) -> Tuple[bool, dict]:
        """
        Detect variant flooding attacks.
        
        PHASE 1.5 HARDENING: Detect when same uploader submits many
        validation requests in short time window, indicating possible
        probing or registration spam attack.
        
        Args:
            platform: Platform identifier
            uploader_platform_id: Uploader ID on platform
            
        Returns:
            (is_flooding, metadata) where metadata contains attack info
        """
        try:
            # Query recent validations from this uploader
            from datetime import timedelta
            cutoff_time = datetime.utcnow() - timedelta(minutes=5)
            
            recent_count = self.db.query(func.count(DecisionAudit.id)).filter(
                DecisionAudit.platform == platform,
                DecisionAudit.uploader_platform_id == uploader_platform_id,
                DecisionAudit.created_at >= cutoff_time,
            ).scalar()
            
            # Threshold: >10 validations in 5 minutes = flooding
            flooding_threshold = 10
            is_flooding = recent_count > flooding_threshold
            
            metadata = {
                "recent_validations": recent_count,
                "threshold": flooding_threshold,
                "time_window_minutes": 5,
                "is_flooding": is_flooding,
            }
            
            if is_flooding:
                logger.warning(
                    f"Variant flooding detected: {uploader_platform_id} "
                    f"on {platform} has {recent_count} validations in 5 min"
                )
            
            return is_flooding, metadata
            
        except Exception as e:
            logger.error(f"Error detecting variant flooding: {e}")
            # Fail-open: don't block on detection error
            return False, {}


def get_validation_service(db: Session) -> ValidationService:
    """
    Dependency injection for ValidationService.
    Used in FastAPI endpoints.
    """
    return ValidationService(db)


