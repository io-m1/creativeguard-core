"""
Application configuration management using Pydantic Settings.
Supports environment variables and .env file loading.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """PostgreSQL database configuration."""

    host: str = "localhost"
    port: int = 5432
    user: str = "creativeguard"
    password: str = "changeme"
    name: str = "creativeguard_db"
    pool_size: int = 20
    max_overflow: int = 10
    echo: bool = False

    @property
    def url(self) -> str:
        """Construct database URL."""
        return f"postgresql+psycopg2://{self.user}:{self.password}@{self.host}:{self.port}/{self.name}"

    model_config = SettingsConfigDict(env_prefix="DB_")


class RedisSettings(BaseSettings):
    """Redis cache and session configuration."""

    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: str | None = None
    max_connections: int = 10
    ttl_validation_cache: int = 3600  # 1 hour
    ttl_rate_limit: int = 60  # 1 minute

    @property
    def url(self) -> str:
        """Construct Redis URL."""
        if self.password:
            return f"redis://:{self.password}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"

    model_config = SettingsConfigDict(env_prefix="REDIS_")


class CelerySettings(BaseSettings):
    """Celery background task configuration."""

    broker_url: str = "redis://localhost:6379/1"
    result_backend: str = "redis://localhost:6379/2"
    task_serializer: str = "json"
    accept_content: list[str] = ["json"]
    result_serializer: str = "json"
    timezone: str = "UTC"
    enable_utc: bool = True
    task_track_started: bool = True
    task_time_limit: int = 30 * 60  # 30 minutes
    task_soft_time_limit: int = 25 * 60  # 25 minutes

    model_config = SettingsConfigDict(env_prefix="CELERY_")


class S3Settings(BaseSettings):
    """AWS S3 object storage configuration."""

    access_key_id: str = ""
    secret_access_key: str = ""
    region: str = "us-east-1"
    bucket_name: str = "creativeguard-thumbnails"
    bucket_private: str = "creativeguard-private"
    enable_ssl: bool = True
    max_upload_size_mb: int = 10
    signed_url_expiry_seconds: int = 3600  # 1 hour
    use_local_s3: bool = False  # For development (LocalStack)
    retention_days: int = 365  # GDPR/CCPA compliance: delete after 1 year
    
    # Aliases for backward compatibility with storage.py
    @property
    def aws_region(self) -> str:
        return self.region
    
    @property
    def aws_access_key(self) -> str:
        return self.access_key_id
    
    @property
    def aws_secret_key(self) -> str:
        return self.secret_access_key
    
    @property
    def s3_bucket(self) -> str:
        return self.bucket_name

    model_config = SettingsConfigDict(env_prefix="S3_")


class SecuritySettings(BaseSettings):
    """Security and authentication configuration."""

    # API key configuration
    api_key_secret: str = "dev-secret-key-change-in-production"
    api_key_algorithm: str = "HS256"
    api_key_expire_hours: int = 24

    # TLS/mTLS
    require_mutual_tls: bool = False
    ca_cert_path: str | None = None
    cert_path: str | None = None
    key_path: str | None = None

    # Rate limiting
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = 1000
    rate_limit_burst_multiplier: float = 1.5
    rate_limit_per_ip: int = 100  # Stricter per-IP limit
    rate_limit_per_platform: int = 10000  # Per-platform burst capacity

    # CORS
    cors_origins: list[str] = ["*"]
    cors_allow_credentials: bool = True
    cors_allow_methods: list[str] = ["GET", "POST", "PUT", "DELETE", "OPTIONS"]
    cors_allow_headers: list[str] = ["*"]

    # Data protection
    encryption_key: str = ""  # 32-byte base64 encoded key required in production
    hash_salt: str = "creativeguard-salt"

    model_config = SettingsConfigDict(env_prefix="SECURITY_")


class ObservabilitySettings(BaseSettings):
    """Logging, monitoring, and error tracking."""

    # Sentry
    sentry_dsn: str | None = None
    sentry_environment: str = "development"
    sentry_trace_sample_rate: float = 0.1

    # Prometheus metrics
    prometheus_enabled: bool = True
    metrics_port: int = 8001
    metrics_path: str = "/metrics"

    # Structured logging
    log_level: str = "INFO"
    log_format: str = "json"  # json or text
    log_requests: bool = True
    log_responses: bool = False  # Don't log response bodies in production

    model_config = SettingsConfigDict(env_prefix="OBSERVABILITY_")


class FingerprintingSettings(BaseSettings):
    """Image fingerprinting algorithm configuration."""

    # Threshold configuration for multi-layer consensus
    phash_threshold: float = 0.95
    dhash_threshold: float = 0.95
    dct_threshold: float = 0.90
    sift_threshold: float = 0.85
    semantic_threshold: float = 0.90

    # Consensus rules
    min_layers_for_consensus: int = 3
    perceptual_weight: float = 0.25
    structural_weight: float = 0.25
    semantic_weight: float = 0.50

    # CLIP model configuration
    clip_model: str = "ViT-B/32"
    clip_cache_dir: str = "/tmp/clip_cache"

    model_config = SettingsConfigDict(env_prefix="FINGERPRINTING_")


class ValidationSettings(BaseSettings):
    """Validation endpoint configuration."""

    # Thumbnail constraints
    max_thumbnail_size_bytes: int = 10 * 1024 * 1024  # 10MB
    allowed_mime_types: list[str] = [
        "image/jpeg",
        "image/png",
        "image/webp",
    ]

    # Validation logic
    default_action_on_error: Literal["ALLOW", "BLOCK", "REVIEW"] = "ALLOW"
    cache_ttl_seconds: int = 3600
    similarity_search_limit: int = 100

    model_config = SettingsConfigDict(env_prefix="VALIDATION_")


class LicenseSettings(BaseSettings):
    """Content licensing configuration."""

    default_license_type: Literal["single-use", "series", "brand"] = "single-use"
    allow_license_upgrades: bool = True
    license_verification_enabled: bool = True

    model_config = SettingsConfigDict(env_prefix="LICENSE_")


class AppSettings(BaseSettings):
    """Root application settings."""

    # Application metadata
    app_name: str = "CreativeGuard Core"
    app_version: str = "0.1.0"
    environment: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = False

    # API configuration
    api_title: str = "CreativeGuard API"
    api_version: str = "1.0.0"
    api_docs_url: str = "/docs"
    api_redoc_url: str = "/redoc"
    host: str = "0.0.0.0"
    port: int = 8000

    # Sub-configurations
    database: DatabaseSettings = DatabaseSettings()
    redis: RedisSettings = RedisSettings()
    celery: CelerySettings = CelerySettings()
    s3: S3Settings = S3Settings()
    security: SecuritySettings = SecuritySettings()
    observability: ObservabilitySettings = ObservabilitySettings()
    fingerprinting: FingerprintingSettings = FingerprintingSettings()
    validation: ValidationSettings = ValidationSettings()
    license: LicenseSettings = LicenseSettings()

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        nested_delimiter="__",
    )


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """
    Get cached application settings singleton.
    Uses LRU cache to avoid re-parsing configuration on every access.
    """
    return AppSettings()


# Export settings instance for use throughout application
settings = get_settings()
