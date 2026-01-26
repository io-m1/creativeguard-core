"""
Production-grade observability: Prometheus metrics, health checks, and performance monitoring.
"""

import time
from functools import wraps
from typing import Callable, Dict
import logging

from prometheus_client import Counter, Histogram, Gauge, Summary
import structlog

logger = structlog.get_logger(__name__)


# ============================================================================
# Prometheus Metrics - Validation Pipeline
# ============================================================================

validation_total = Counter(
    "creativeguard_validations_total",
    "Total validation requests processed",
    ["platform_id", "decision", "has_match"],
)

validation_latency = Histogram(
    "creativeguard_validation_latency_seconds",
    "Validation request latency",
    ["decision"],
    buckets=(0.01, 0.05, 0.1, 0.2, 0.5, 1.0, 2.0),
)

fingerprinting_latency = Histogram(
    "creativeguard_fingerprinting_latency_seconds",
    "Fingerprinting operation latency",
    ["fingerprint_type"],
    buckets=(0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0),
)

similarity_search_latency = Histogram(
    "creativeguard_similarity_search_latency_seconds",
    "Similarity search latency in vector DB",
    buckets=(0.01, 0.05, 0.1, 0.2, 0.5, 1.0),
)

cache_operations = Counter(
    "creativeguard_cache_operations_total",
    "Cache operations",
    ["operation", "status"],  # operation: hit/miss, status: success/failure
)

cache_hit_ratio = Gauge(
    "creativeguard_cache_hit_ratio",
    "Cache hit ratio (0.0 - 1.0)",
)

# ============================================================================
# Prometheus Metrics - Registration & Data
# ============================================================================

registrations_total = Counter(
    "creativeguard_registrations_total",
    "Total registered thumbnails",
    ["platform_id", "license_type"],
)

registrations_active = Gauge(
    "creativeguard_registrations_active",
    "Currently active registrations by platform",
    ["platform_id"],
)

database_query_latency = Histogram(
    "creativeguard_database_query_latency_seconds",
    "Database query latency",
    ["query_type"],
    buckets=(0.001, 0.01, 0.05, 0.1, 0.5, 1.0),
)

# ============================================================================
# Prometheus Metrics - Appeals & Governance
# ============================================================================

appeals_created = Counter(
    "creativeguard_appeals_created_total",
    "Appeals created",
    ["reason"],
)

appeals_resolved = Counter(
    "creativeguard_appeals_resolved_total",
    "Appeals resolved",
    ["resolution"],
)

appeals_pending = Gauge(
    "creativeguard_appeals_pending",
    "Currently pending appeals",
    ["platform_id"],
)

# ============================================================================
# Prometheus Metrics - System Health
# ============================================================================

errors_total = Counter(
    "creativeguard_errors_total",
    "Total errors",
    ["error_type", "endpoint"],
)

api_requests_total = Counter(
    "creativeguard_api_requests_total",
    "Total API requests",
    ["method", "endpoint", "status_code"],
)

api_request_latency = Histogram(
    "creativeguard_api_request_latency_seconds",
    "API request latency",
    ["endpoint"],
    buckets=(0.01, 0.05, 0.1, 0.5, 1.0, 2.0),
)

rate_limit_hits = Counter(
    "creativeguard_rate_limit_hits_total",
    "Rate limit violations",
    ["platform_id"],
)

# Service availability
service_available = Gauge(
    "creativeguard_service_available",
    "Service availability (1=up, 0=down)",
    ["service"],  # database, redis, vectordb, etc
)

# ============================================================================
# Prometheus Metrics - Security & Compliance
# ============================================================================

security_events = Counter(
    "creativeguard_security_events_total",
    "Security events",
    ["event_type"],  # invalid_key, tampered_request, sql_injection_attempt, etc
)

consensus_decisions = Counter(
    "creativeguard_consensus_decisions_total",
    "Decisions made by consensus voting",
    ["decision", "agreement_count"],
)

false_positive_reports = Counter(
    "creativeguard_false_positive_reports_total",
    "False positive reports via appeals",
    ["platform_id"],
)

# ============================================================================
# Prometheus Metrics - Vector DB
# ============================================================================

vectordb_operations = Counter(
    "creativeguard_vectordb_operations_total",
    "Vector DB operations",
    ["operation", "status"],
)

vectordb_index_size = Gauge(
    "creativeguard_vectordb_index_size",
    "Vector DB index size (number of vectors)",
)

# ============================================================================
# Decorators for Automatic Instrumentation
# ============================================================================


def track_validation_latency(func: Callable) -> Callable:
    """Decorator to track validation endpoint latency."""
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = await func(*args, **kwargs)
            decision = result.get("decision") if isinstance(result, dict) else "unknown"
            validation_latency.labels(decision=decision).observe(time.time() - start_time)
            return result
        except Exception as e:
            validation_latency.labels(decision="error").observe(time.time() - start_time)
            raise

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        start_time = time.time()
        try:
            result = func(*args, **kwargs)
            decision = result.get("decision") if isinstance(result, dict) else "unknown"
            validation_latency.labels(decision=decision).observe(time.time() - start_time)
            return result
        except Exception as e:
            validation_latency.labels(decision="error").observe(time.time() - start_time)
            raise

    if getattr(func, "__name__", "").startswith("async_"):
        return async_wrapper
    return sync_wrapper


def track_fingerprinting_latency(fingerprint_type: str) -> Callable:
    """Decorator to track fingerprinting latency."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                fingerprinting_latency.labels(fingerprint_type=fingerprint_type).observe(
                    time.time() - start_time
                )
                return result
            except Exception as e:
                fingerprinting_latency.labels(fingerprint_type=fingerprint_type).observe(
                    time.time() - start_time
                )
                raise
        return wrapper
    return decorator


def track_db_query_latency(query_type: str) -> Callable:
    """Decorator to track database query latency."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                database_query_latency.labels(query_type=query_type).observe(
                    time.time() - start_time
                )
                return result
            except Exception as e:
                database_query_latency.labels(query_type=query_type).observe(
                    time.time() - start_time
                )
                raise
        return wrapper
    return decorator


# ============================================================================
# Health Check Aggregator
# ============================================================================


class HealthChecker:
    """Aggregates health checks for all services."""

    def __init__(self):
        self.checks = {}

    def register_check(self, service_name: str, check_func: Callable):
        """Register a health check function."""
        self.checks[service_name] = check_func

    async def get_health_status(self) -> Dict:
        """Get overall health status."""
        status = {
            "status": "healthy",
            "timestamp": time.time(),
            "services": {},
        }

        for service_name, check_func in self.checks.items():
            try:
                is_healthy = (
                    check_func() if not asyncio.iscoroutinefunction(check_func)
                    else await check_func()
                )
                status["services"][service_name] = {
                    "healthy": is_healthy,
                    "status": "up" if is_healthy else "down",
                }
                service_available.labels(service=service_name).set(1 if is_healthy else 0)
            except Exception as e:
                status["services"][service_name] = {
                    "healthy": False,
                    "status": "down",
                    "error": str(e),
                }
                service_available.labels(service=service_name).set(0)

        # Overall status is healthy only if all are healthy
        all_healthy = all(
            s.get("healthy", False) for s in status["services"].values()
        )
        status["status"] = "healthy" if all_healthy else "degraded"

        return status


# Global health checker
health_checker = HealthChecker()


# ============================================================================
# Performance Benchmarking
# ============================================================================


class PerformanceBenchmark:
    """Track performance metrics for specific operations."""

    def __init__(self, operation_name: str):
        self.operation_name = operation_name
        self.summary = Summary(
            f"creativeguard_{operation_name}_duration_seconds",
            f"Duration of {operation_name}",
        )

    def measure(self, func: Callable) -> Callable:
        """Decorator to measure function execution time."""
        @wraps(func)
        def wrapper(*args, **kwargs):
            with self.summary.time():
                return func(*args, **kwargs)
        return wrapper

    @property
    def percentiles(self) -> Dict:
        """Get performance percentiles."""
        return {
            "p50": self.summary._value.percentile(0.5),
            "p95": self.summary._value.percentile(0.95),
            "p99": self.summary._value.percentile(0.99),
        }


# ============================================================================
# Structured Logging Integration
# ============================================================================


def log_validation_decision(
    platform_id: str,
    decision: str,
    confidence: float,
    fingerprints: Dict,
    has_match: bool,
    latency_ms: float,
):
    """Log validation decision with context."""
    validation_total.labels(
        platform_id=platform_id,
        decision=decision,
        has_match=has_match,
    ).inc()

    logger.info(
        "validation_decision",
        platform_id=platform_id,
        decision=decision,
        confidence=confidence,
        has_match=has_match,
        latency_ms=latency_ms,
        fingerprints_count=len(fingerprints) if fingerprints else 0,
    )


def log_security_event(
    event_type: str,
    platform_id: Optional[str] = None,
    details: Optional[Dict] = None,
):
    """Log security event."""
    security_events.labels(event_type=event_type).inc()

    logger.warning(
        "security_event",
        event_type=event_type,
        platform_id=platform_id,
        details=details,
    )


def log_consensus_decision(
    decision: str,
    agreement_count: int,
    similarity_scores: Dict,
):
    """Log consensus-based decision."""
    consensus_decisions.labels(
        decision=decision,
        agreement_count=agreement_count,
    ).inc()

    logger.info(
        "consensus_decision",
        decision=decision,
        agreement_count=agreement_count,
        perceptual=similarity_scores.get("perceptual"),
        semantic=similarity_scores.get("semantic"),
    )


# ============================================================================
# Import asyncio for health checker
# ============================================================================
import asyncio
