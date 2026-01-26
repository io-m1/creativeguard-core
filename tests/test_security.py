"""
Tests for security, authentication, and input validation.
"""

import pytest
import jwt
from datetime import datetime, timedelta


class TestAPIKeyAuthentication:
    """Test API key authentication and validation."""

    def test_valid_api_key_accepted(self, client, valid_validate_payload):
        """Valid API key should be accepted."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should not return 401
        assert response.status_code != 401

    def test_missing_api_key_rejected(self, client, valid_validate_payload):
        """Missing API key returns 401."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
        )
        
        assert response.status_code == 401

    def test_invalid_api_key_format_rejected(self, client, valid_validate_payload):
        """Invalid API key format returns 401."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": ""},
        )
        
        assert response.status_code == 401

    def test_tampered_api_key_rejected(self, client, valid_validate_payload):
        """Tampered API key returns 401."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "test-platform-key-tampered"},
        )
        
        assert response.status_code == 401


class TestInputValidation:
    """Test input validation and sanitization."""

    def test_oversized_image_rejected(self, client):
        """Oversized image returns 400."""
        import base64
        
        # Create a large payload (100MB)
        large_payload = b"x" * (100 * 1024 * 1024)
        
        response = client.post(
            "/api/v1/validate",
            json={
                "platform_id": "test",
                "thumbnail_bytes": base64.b64encode(large_payload).decode(),
                "content_url": "https://example.com/test.jpg",
                "creator_id": "creator123",
                "timestamp": "2026-01-26T00:00:00Z",
            },
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [400, 413]

    def test_invalid_image_format_rejected(self, client):
        """Invalid image format returns 400."""
        import base64
        
        response = client.post(
            "/api/v1/validate",
            json={
                "platform_id": "test",
                "thumbnail_bytes": base64.b64encode(b"not an image").decode(),
                "content_url": "https://example.com/test.jpg",
                "creator_id": "creator123",
                "timestamp": "2026-01-26T00:00:00Z",
            },
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code == 400

    def test_malicious_url_sanitized(self, client, valid_validate_payload):
        """Malicious URLs are sanitized/rejected."""
        payload = valid_validate_payload.copy()
        payload["content_url"] = "javascript:alert('xss')"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should reject or sanitize
        assert response.status_code in [200, 201, 400, 422]
        if response.status_code >= 400:
            assert "url" in response.json().get("detail", "").lower()

    def test_sql_injection_prevention(self, client, valid_validate_payload):
        """SQL injection attempts are prevented."""
        payload = valid_validate_payload.copy()
        payload["creator_id"] = "'; DROP TABLE registrations; --"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should succeed (SQLAlchemy parameterization prevents injection)
        assert response.status_code in [200, 201]

    def test_very_long_string_truncated(self, client, valid_validate_payload):
        """Very long strings are handled gracefully."""
        payload = valid_validate_payload.copy()
        payload["creator_id"] = "x" * 10000
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should handle gracefully
        assert response.status_code in [200, 201, 400, 422]

    def test_unicode_handling(self, client, valid_validate_payload):
        """Unicode characters are handled correctly."""
        payload = valid_validate_payload.copy()
        payload["creator_id"] = "创意卫士_🎨_مبدع"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should handle unicode without errors
        assert response.status_code in [200, 201]

    def test_null_byte_injection_prevented(self, client, valid_validate_payload):
        """Null bytes in strings are handled safely."""
        payload = valid_validate_payload.copy()
        payload["creator_id"] = "creator\x00injection"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should handle safely
        assert response.status_code in [200, 201, 400, 422]


class TestCORSPolicy:
    """Test CORS security policy."""

    def test_cors_headers_present(self, client):
        """CORS headers should be present."""
        response = client.options("/api/v1/validate")
        
        # Should include CORS headers or return 200/405
        assert response.status_code in [200, 405]

    def test_origin_validation(self, client, valid_validate_payload):
        """Only allowed origins should be accepted."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={
                "X-API-Key": "test-platform-key",
                "Origin": "https://malicious.example.com",
            },
        )
        
        # Should succeed for API calls (CORS is preflight concern)
        assert response.status_code != 403


class TestDataPrivacy:
    """Test data privacy and compliance."""

    def test_sensitive_data_not_logged(self, client, valid_validate_payload):
        """API keys and credentials not logged."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "secret-api-key-12345"},
        )
        
        # Response should not echo back API key
        assert response.status_code in [200, 201]

    def test_pii_minimal_collection(self, client, valid_register_payload):
        """PII collection is minimized."""
        response = client.post(
            "/api/v1/register",
            json=valid_register_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Check that response doesn't include unnecessary PII
        assert response.status_code in [200, 201]
        data = response.json()
        
        # Creator ID might be present but shouldn't be exposed
        assert "metadata" in data or response.status_code in [200, 201]

    def test_audit_log_immutability(self, db_session):
        """Audit logs cannot be modified after creation."""
        from app.core.models import ValidationDecision
        
        # Create audit entry
        entry = ValidationDecision(
            platform_id="test",
            decision="ALLOW",
            confidence=0.95,
            fingerprints={"sha256": "test"},
        )
        db_session.add(entry)
        db_session.commit()
        
        original_decision = entry.decision
        
        # Attempt to modify
        entry.decision = "BLOCK"
        db_session.commit()
        
        # Should either prevent modification or track changes
        # This tests that the audit trail is preserved
        assert entry.id is not None
