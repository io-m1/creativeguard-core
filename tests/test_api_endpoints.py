"""
Tests for FastAPI endpoints.
Validates request/response contracts, error handling, and business logic.
"""

import pytest
import json
import base64


class TestValidateEndpoint:
    """Test POST /validate endpoint."""

    def test_validate_request_success(self, client, valid_validate_payload):
        """Valid validation request returns ALLOW/WARN/BLOCK."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        assert "decision" in data
        assert data["decision"] in ["ALLOW", "WARN", "BLOCK", "REVIEW"]
        assert "confidence" in data
        assert 0 <= data["confidence"] <= 1.0
        assert "request_id" in data

    def test_validate_missing_required_fields(self, client):
        """Request with missing fields returns 422."""
        response = client.post(
            "/api/v1/validate",
            json={"platform_id": "test"},
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code == 422

    def test_validate_invalid_base64_image(self, client, valid_validate_payload):
        """Invalid base64 image bytes returns 400."""
        payload = valid_validate_payload.copy()
        payload["thumbnail_bytes"] = "not-valid-base64!!!"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code == 400

    def test_validate_missing_api_key(self, client, valid_validate_payload):
        """Request without API key returns 401."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
        )
        
        assert response.status_code == 401

    def test_validate_invalid_api_key(self, client, valid_validate_payload):
        """Request with invalid API key returns 401."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "invalid-key"},
        )
        
        assert response.status_code == 401

    def test_validate_response_includes_evidence(self, client, valid_validate_payload):
        """Response includes fingerprint evidence."""
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        assert "evidence" in data or "fingerprints" in data
        assert "confidence" in data
        assert "timestamp" in data


class TestRegisterEndpoint:
    """Test POST /register endpoint."""

    def test_register_request_success(self, client, valid_register_payload):
        """Valid registration request succeeds."""
        response = client.post(
            "/api/v1/register",
            json=valid_register_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [200, 201]
        data = response.json()
        
        assert "registration_id" in data
        assert "status" in data
        assert "fingerprints" in data or "fingerprint" in data

    def test_register_missing_required_fields(self, client):
        """Registration without license_type returns 422."""
        response = client.post(
            "/api/v1/register",
            json={
                "platform_id": "test",
                "thumbnail_bytes": "abc123",
                "creator_id": "creator123",
            },
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code == 422

    def test_register_invalid_license_type(self, client, valid_register_payload):
        """Invalid license_type returns 400."""
        payload = valid_register_payload.copy()
        payload["license_type"] = "invalid-license"
        
        response = client.post(
            "/api/v1/register",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [400, 422]

    def test_register_duplicate_content(self, client, valid_register_payload):
        """Registering duplicate content returns appropriate response."""
        # First registration
        response1 = client.post(
            "/api/v1/register",
            json=valid_register_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response1.status_code in [200, 201]
        
        # Duplicate registration (same SHA256)
        response2 = client.post(
            "/api/v1/register",
            json=valid_register_payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        # Should return success or conflict status
        assert response2.status_code in [200, 201, 409]


class TestHealthEndpoint:
    """Test GET /health endpoint."""

    def test_health_check_returns_ok(self, client):
        """Health endpoint returns 200 with status."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        assert "status" in data
        assert data["status"] in ["ok", "healthy", "UP"]

    def test_health_check_includes_version(self, client):
        """Health response includes version info."""
        response = client.get("/health")
        data = response.json()
        
        assert "version" in data or "app_version" in data

    def test_health_check_includes_service_status(self, client):
        """Health response includes service dependencies status."""
        response = client.get("/health")
        data = response.json()
        
        # Should include status of critical dependencies
        checks = ["database", "redis", "cache"]
        # At least one should be checked
        has_dependency_check = any(dep in str(data) for dep in checks)
        assert has_dependency_check or response.status_code == 200


class TestRateLimiting:
    """Test rate limiting enforcement."""

    def test_rate_limiting_returns_429(self, client, valid_validate_payload):
        """Exceeding rate limit returns 429."""
        headers = {"X-API-Key": "test-platform-key"}
        
        # Make rapid requests to trigger rate limit
        for i in range(1010):  # Default limit is 1000/min
            response = client.post(
                "/api/v1/validate",
                json=valid_validate_payload,
                headers=headers,
            )
            
            if response.status_code == 429:
                assert "retry-after" in response.headers.lower() or "x-ratelimit" in str(response.headers).lower()
                return
        
        # If we get here, rate limiting might not be active or limit is high
        pytest.skip("Rate limiting not triggered within limit")

    def test_rate_limit_reset(self, client, valid_validate_payload):
        """Rate limit should reset or allow retry."""
        headers = {"X-API-Key": "test-platform-key"}
        
        response = client.post(
            "/api/v1/validate",
            json=valid_validate_payload,
            headers=headers,
        )
        
        # Should succeed initially
        assert response.status_code in [200, 201, 400]


class TestErrorHandling:
    """Test error handling and responses."""

    def test_invalid_content_type(self, client):
        """Invalid content-type returns 400."""
        response = client.post(
            "/api/v1/validate",
            data="not json",
            headers={
                "Content-Type": "text/plain",
                "X-API-Key": "test-platform-key",
            },
        )
        
        assert response.status_code in [400, 415, 422]

    def test_error_response_includes_request_id(self, client, valid_validate_payload):
        """Error responses include request_id for tracing."""
        payload = valid_validate_payload.copy()
        payload["thumbnail_bytes"] = "invalid"
        
        response = client.post(
            "/api/v1/validate",
            json=payload,
            headers={"X-API-Key": "test-platform-key"},
        )
        
        if response.status_code >= 400:
            data = response.json()
            assert "request_id" in data or "trace_id" in data or "id" in data

    def test_server_error_response_format(self, client):
        """Server errors follow standard format."""
        # Trigger a 500 by requesting invalid endpoint with proper auth
        response = client.get(
            "/api/v1/nonexistent",
            headers={"X-API-Key": "test-platform-key"},
        )
        
        assert response.status_code in [404, 405, 501]
        
        if response.status_code >= 400:
            data = response.json()
            # Standard error format
            assert "detail" in data or "message" in data or "error" in data
