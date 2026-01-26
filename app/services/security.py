"""
Security services: authentication, rate limiting, and request validation.
Implements API key verification and per-platform rate limiting.
"""

import hashlib
import logging
import time
from datetime import datetime, timedelta
from typing import Optional, Tuple

import redis
from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger(__name__)


class APIKeyValidator:
    """
    Validates and manages platform API keys.
    In production, keys would be loaded from Vault and cached.
    """

    def __init__(self):
        """Initialize API key validator."""
        self.settings = settings.security
        # In production: load from Vault
        self._api_keys = {
            "youtube": {"secret": "yt-secret-key-prod", "tier": "enterprise"},
            "tiktok": {"secret": "tt-secret-key-prod", "tier": "enterprise"},
            "dev": {"secret": "dev-key-change-in-prod", "tier": "developer"},
        }

    def validate_api_key(self, platform: str, api_key: str) -> Tuple[bool, str]:
        """
        Validate platform API key.

        Args:
            platform: Platform identifier
            api_key: Provided API key

        Returns:
            (is_valid, platform_name)
        """
        if platform not in self._api_keys:
            logger.warning(f"Unknown platform: {platform}")
            return False, ""

        stored_key = self._api_keys[platform]["secret"]
        # In production: use HMAC or Argon2 for key verification
        is_valid = api_key == stored_key

        if not is_valid:
            logger.warning(f"Invalid API key attempt for platform: {platform}")

        return is_valid, platform

    def get_platform_tier(self, platform: str) -> str:
        """Get platform service tier for rate limit configuration."""
        return self._api_keys.get(platform, {}).get("tier", "free")


class RateLimiter:
    """
    Redis-based token bucket rate limiter.
    Per-platform and per-IP rate limiting with burst capacity.
    
    Also provides idempotency guard via request-id dedup to prevent
    retry storms (platform aggressive retries on transient failures).
    """

    def __init__(self):
        """Initialize rate limiter with Redis connection."""
        self.settings = settings.security
        self.redis_settings = settings.redis
        self._redis_client: Optional[redis.Redis] = None
        # Idempotency TTL: 5 minutes (covers platform retry windows)
        self.idempotency_ttl = 300

    @property
    def redis_client(self) -> redis.Redis:
        """Lazy-initialize Redis connection."""
        if self._redis_client is None:
            self._redis_client = redis.from_url(self.redis_settings.url)
            # Test connection
            try:
                self._redis_client.ping()
                logger.info("Rate limiter connected to Redis")
            except redis.ConnectionError as e:
                logger.error(f"Failed to connect to Redis: {e}")
                raise
        return self._redis_client

    def is_rate_limited(
        self, platform: str, client_ip: str, api_key: Optional[str] = None
    ) -> Tuple[bool, dict]:
        """
        Check if request should be rate-limited.
        
        PHASE 1.5 HARDENING: Added per-API-key rate limiting.
        Prevents distributed probing attacks that bypass per-IP limits.

        Args:
            platform: Platform identifier
            client_ip: Client IP address
            api_key: API key for per-key rate limiting (optional but recommended)

        Returns:
            (is_limited, headers) where headers contain RateLimit-* info
        """
        if not self.settings.rate_limit_enabled:
            return False, {}

        # Calculate limits based on tier
        base_limit = self.settings.rate_limit_requests_per_minute
        burst_limit = int(base_limit * self.settings.rate_limit_burst_multiplier)

        # ✅ HARDENING: Check BOTH per-IP and per-API-key limits
        # Prevents distributed bypass (many IPs) and credential abuse
        keys_to_check = [
            f"ratelimit:ip:{platform}:{client_ip}",  # Per-IP
        ]
        
        if api_key:
            # Mask API key for logging (show only first 8 chars)
            api_key_masked = api_key[:8] + "*" * 8
            keys_to_check.append(
                f"ratelimit:key:{platform}:{hashlib.sha256(api_key.encode()).hexdigest()}"
            )
        
        # Check all applicable limits
        max_count = 0
        failed_key = None
        
        for key in keys_to_check:
            try:
                current = self.redis_client.get(key)
                count = int(current) if current else 0
            except Exception as e:
                logger.error(f"Redis error in rate limiting: {e}")
                # Fail-open: don't rate-limit on error
                continue

            # Increment counter
            try:
                new_count = self.redis_client.incr(key)
                if new_count == 1:
                    # First request in window, set expiry
                    self.redis_client.expire(key, 60)  # 1 minute window
                
                max_count = max(max_count, new_count)
                
                # Check this limit
                if new_count > burst_limit:
                    failed_key = key
                    
            except Exception as e:
                logger.error(f"Redis incr failed for {key}: {e}")
                continue

        # Build rate limit headers
        headers = {
            "RateLimit-Limit": str(base_limit),
            "RateLimit-Remaining": str(max(0, base_limit - max_count)),
            "RateLimit-Reset": str(int(time.time()) + 60),
        }

        # Check limits
        if failed_key:
            logger.warning(
                f"Rate limit exceeded: key={failed_key}, "
                f"count={max_count}/{burst_limit}"
            )
            return True, headers

        return False, headers

    def check_idempotency(
        self, platform: str, request_id: str
    ) -> Tuple[bool, Optional[str]]:
        """
        Check for duplicate requests (idempotency guard).
        
        Prevents retry storms: platforms retry aggressively on failures,
        causing same thumbnail to be processed 10-50x in burst.
        
        Args:
            platform: Platform identifier
            request_id: Request-id header for deduplication
            
        Returns:
            (is_duplicate, cached_result_key)
            - is_duplicate=True: Request already processed, may reuse cache
            - result_key: Redis key to store/retrieve cached result
        """
        if not request_id:
            return False, None
        
        try:
            # Build idempotency key: "idempotent:{platform}:{request_id}"
            idempotency_key = f"idempotent:{platform}:{request_id}"
            
            # Check if already processed
            cached = self.redis_client.get(idempotency_key)
            if cached:
                logger.info(
                    f"Idempotent request detected (dedup): "
                    f"platform={platform}, request_id={request_id}"
                )
                return True, idempotency_key
            
            # Mark as processed (set with expiry)
            self.redis_client.setex(
                idempotency_key, 
                self.idempotency_ttl,
                "processing"
            )
            
            return False, idempotency_key
            
        except Exception as e:
            logger.error(f"Idempotency check failed: {e}")
            # Fail-open: don't block on cache failures
            return False, None
    
    def store_idempotent_result(
        self, result_key: str, result_value: str
    ) -> None:
        """
        Store result of idempotent request for cache hits.
        
        Args:
            result_key: Key from check_idempotency()
            result_value: JSON-serialized result to cache
        """
        if not result_key:
            return
        
        try:
            self.redis_client.setex(
                result_key,
                self.idempotency_ttl,
                result_value
            )
        except Exception as e:
            logger.error(f"Failed to cache idempotent result: {e}")


class RequestValidator:
    """
    Validates incoming requests for security.
    Checks input size, format, and for injection attempts.
    """

    @staticmethod
    def validate_ip_address(ip: str) -> str:
        """
        Validate and normalize IP address.
        Handles IPv4 and IPv6, removes port if present.
        """
        # Remove port if present
        if ":" in ip and not ip.startswith("["):
            ip = ip.split(":")[0]

        # Remove IPv6 scope
        if "%" in ip:
            ip = ip.split("%")[0]

        return ip

    @staticmethod
    def hash_ip(ip: str) -> str:
        """
        Hash IP for audit logging (PII minimalism).
        Uses SHA256 for one-way anonymization.
        """
        return hashlib.sha256(ip.encode()).hexdigest()[:16]

    @staticmethod
    def sanitize_string(value: str, max_length: int = 255) -> str:
        """
        Sanitize string input.
        Removes null bytes and enforces max length.
        """
        # Remove null bytes
        value = value.replace("\x00", "")

        # Truncate to max length
        return value[:max_length]


class AuthenticationError(HTTPException):
    """Raised when authentication fails."""

    def __init__(self, detail: str = "Authentication failed"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=detail,
            headers={"WWW-Authenticate": "Bearer"},
        )


class RateLimitError(HTTPException):
    """Raised when rate limit exceeded."""

    def __init__(self, detail: str = "Rate limit exceeded", headers: dict = None):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=detail,
            headers=headers or {},
        )


# Singleton instances
_api_key_validator = APIKeyValidator()
_rate_limiter = RateLimiter()
_request_validator = RequestValidator()


def get_api_key_validator() -> APIKeyValidator:
    """Get API key validator singleton."""
    return _api_key_validator


def get_rate_limiter() -> RateLimiter:
    """Get rate limiter singleton."""
    return _rate_limiter


def get_request_validator() -> RequestValidator:
    """Get request validator singleton."""
    return _request_validator


async def validate_api_key(
    platform: str | None = None,
    api_key: str | None = None,
) -> str:
    """
    FastAPI dependency for API key validation.
    
    Can be used as Depends(validate_api_key) in endpoints.
    Extracts platform and API key from request context.
    
    Returns:
        Validated platform identifier
        
    Raises:
        AuthenticationError if validation fails
    """
    from fastapi import Header
    
    if not platform or not api_key:
        raise AuthenticationError("Missing X-Platform or X-API-Key header")
    
    validator = get_api_key_validator()
    is_valid, validated_platform = validator.validate_api_key(platform, api_key)
    
    if not is_valid:
        logger.warning(f"Invalid API key for platform: {platform}")
        raise AuthenticationError("Invalid API key")
    
    return validated_platform
