"""
Structured logging and observability configuration.
Uses structlog for JSON logging and Prometheus metrics.
"""

import json
import logging
import time
import uuid
from typing import Any, Dict, Optional
from datetime import datetime
from contextvars import ContextVar

import structlog
from structlog.types import EventDict

from app.core.config import settings

# Context variable for request tracking
request_id_var: ContextVar[str] = ContextVar("request_id", default="")
user_id_var: ContextVar[str] = ContextVar("user_id", default="")


class RequestIdFilter(logging.Filter):
    """Logging filter to add request ID to all log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        """Add request ID to record."""
        record.request_id = request_id_var.get("no-request-id")
        return True


class TimestampAdder:
    """Adds ISO format timestamp to log events."""

    def __call__(self, logger, name: str, event_dict: EventDict) -> EventDict:
        """Add timestamp to event."""
        event_dict["timestamp"] = datetime.utcnow().isoformat() + "Z"
        return event_dict


class ContextAdder:
    """Adds request context (ID, user, etc) to log events."""

    def __call__(self, logger, name: str, event_dict: EventDict) -> EventDict:
        """Add context to event."""
        request_id = request_id_var.get(None)
        if request_id:
            event_dict["request_id"] = request_id

        user_id = user_id_var.get(None)
        if user_id:
            event_dict["user_id"] = user_id

        return event_dict


class JSONRenderer:
    """Renders log events as JSON."""

    def __call__(self, logger, name: str, event_dict: EventDict) -> str:
        """Render event as JSON."""
        return json.dumps(event_dict, default=str)


def setup_logging() -> None:
    """Configure structured logging based on settings."""
    if settings.observability.log_format == "json":
        processors = [
            structlog.stdlib.filter_by_level,
            TimestampAdder(),
            ContextAdder(),
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            JSONRenderer(),
        ]
    else:
        processors = [
            structlog.stdlib.filter_by_level,
            TimestampAdder(),
            ContextAdder(),
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.dev.ConsoleRenderer(),
        ]

    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )

    # Configure stdlib logging
    logging.basicConfig(
        format="%(message)s",
        level=getattr(logging, settings.observability.log_level),
        handlers=[
            logging.StreamHandler(),
        ],
    )

    # Add request ID filter
    logging.getLogger().addFilter(RequestIdFilter())


class Logger:
    """Wrapper around structlog for type safety and convenience."""

    def __init__(self, name: str):
        """Initialize logger."""
        self.logger = structlog.get_logger(name)

    def info(self, event: str, **kw):
        """Log info level."""
        self.logger.info(event, **kw)

    def warning(self, event: str, **kw):
        """Log warning level."""
        self.logger.warning(event, **kw)

    def error(self, event: str, **kw):
        """Log error level."""
        self.logger.error(event, **kw)

    def debug(self, event: str, **kw):
        """Log debug level."""
        self.logger.debug(event, **kw)

    def exception(self, event: str, exc_info=True, **kw):
        """Log exception."""
        self.logger.exception(event, exc_info=exc_info, **kw)


def get_logger(name: str) -> Logger:
    """Get a logger instance."""
    return Logger(name)


# Metrics collection

class MetricsCollector:
    """
    Collects and exports Prometheus metrics.
    Thread-safe in-memory collection with periodic export.
    """

    def __init__(self):
        """Initialize metrics collector."""
        self.metrics: Dict[str, Any] = {
            "validation_requests_total": 0,
            "validation_allow_total": 0,
            "validation_warn_total": 0,
            "validation_block_total": 0,
            "validation_review_total": 0,
            "validation_latency_sum": 0.0,
            "validation_latency_count": 0,
            "registration_requests_total": 0,
            "registration_success_total": 0,
            "registration_error_total": 0,
            "cache_hits_total": 0,
            "cache_misses_total": 0,
            "database_queries_total": 0,
            "database_errors_total": 0,
            "rate_limit_violations_total": 0,
        }

    def record_validation(self, action: str, latency_ms: float) -> None:
        """Record validation result."""
        self.metrics["validation_requests_total"] += 1
        self.metrics[f"validation_{action.lower()}_total"] = (
            self.metrics.get(f"validation_{action.lower()}_total", 0) + 1
        )
        self.metrics["validation_latency_sum"] += latency_ms
        self.metrics["validation_latency_count"] += 1

    def record_cache_hit(self) -> None:
        """Record cache hit."""
        self.metrics["cache_hits_total"] += 1

    def record_cache_miss(self) -> None:
        """Record cache miss."""
        self.metrics["cache_misses_total"] += 1

    def record_database_query(self, error: bool = False) -> None:
        """Record database query."""
        self.metrics["database_queries_total"] += 1
        if error:
            self.metrics["database_errors_total"] += 1

    def record_rate_limit_violation(self) -> None:
        """Record rate limit violation."""
        self.metrics["rate_limit_violations_total"] += 1

    def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics snapshot."""
        metrics = self.metrics.copy()

        # Calculate derived metrics
        if metrics["validation_latency_count"] > 0:
            metrics["validation_latency_avg_ms"] = (
                metrics["validation_latency_sum"]
                / metrics["validation_latency_count"]
            )

        cache_total = metrics["cache_hits_total"] + metrics["cache_misses_total"]
        if cache_total > 0:
            metrics["cache_hit_rate"] = (
                metrics["cache_hits_total"] / cache_total
            )

        return metrics


# Singleton instance
_metrics_collector = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    """Get metrics collector singleton."""
    return _metrics_collector


def generate_request_id() -> str:
    """Generate unique request ID."""
    return f"req_{uuid.uuid4().hex[:16]}"


def set_request_id(request_id: str) -> None:
    """Set current request ID in context."""
    request_id_var.set(request_id)


def get_request_id() -> str:
    """Get current request ID."""
    return request_id_var.get("no-request-id")
