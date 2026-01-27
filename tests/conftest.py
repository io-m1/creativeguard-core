"""
Pytest configuration and shared fixtures.
"""

import os
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient
from PIL import Image
from io import BytesIO
import hashlib

os.environ["ENVIRONMENT"] = "test"

from app.main import app
from app.core.db import Base
from app.core.config import settings
from app.core.models import Registration, DecisionAudit
from app.services.fingerprinting import FingerprintingService


@pytest.fixture(scope="session")
def test_db_url():
    """Create test database URL."""
    return "sqlite:///:memory:"


@pytest.fixture(scope="session")
def engine(test_db_url):
    """Create test database engine."""
    engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture(scope="session")
def SessionLocal(engine):
    """Create test session factory."""
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture
def db_session(SessionLocal):
    """Provide test database session."""
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


@pytest.fixture
def client(sample_api_key):
    """FastAPI test client with authentication headers."""
    return TestClient(app, headers={
        "X-Platform": "dev",
        "X-API-Key": sample_api_key
    })


@pytest.fixture
def sample_image_bytes():
    """Generate a sample test image."""
    img = Image.new("RGB", (256, 256), color=(73, 109, 137))
    img_bytes = BytesIO()
    img.save(img_bytes, format="PNG")
    return img_bytes.getvalue()


@pytest.fixture
def sample_image_sha256(sample_image_bytes):
    """Compute SHA256 of sample image."""
    return hashlib.sha256(sample_image_bytes).hexdigest()


@pytest.fixture
def sample_api_key():
    """Sample API key for testing."""
    return "dev-key-change-in-prod"


@pytest.fixture
def mock_fingerprinting_service(monkeypatch):
    """Mock fingerprinting service for deterministic tests."""
    service = FingerprintingService()
    
    original_generate = service.generate_fingerprint
    
    def mock_generate(thumbnail_bytes):
        """Return consistent test fingerprint."""
        return {
            "sha256": hashlib.sha256(thumbnail_bytes).hexdigest(),
            "phash": "f000000000000000",
            "dhash": "f000000000000000",
            "ahash": "f000000000000000",
            "dct_hash": "test_dct",
            "clip_embedding": [0.5] * 512,
        }
    
    monkeypatch.setattr(service, "generate_fingerprint", mock_generate)
    return service


@pytest.fixture
def valid_validate_payload(sample_image_bytes):
    """Valid validation request payload."""
    import base64
    return {
        "platform_id": "test-platform",
        "thumbnail_bytes": base64.b64encode(sample_image_bytes).decode(),
        "content_url": "https://example.com/thumbnail.jpg",
        "creator_id": "creator123",
        "timestamp": "2026-01-26T00:00:00Z",
    }


@pytest.fixture
def valid_register_payload(sample_image_bytes):
    """Valid registration request payload."""
    import base64
    return {
        "platform_id": "test-platform",
        "thumbnail_bytes": base64.b64encode(sample_image_bytes).decode(),
        "content_url": "https://example.com/original.jpg",
        "creator_id": "creator123",
        "license_type": "cc-by",
        "metadata": {
            "title": "Sample Content",
            "description": "Test thumbnail",
        },
    }
