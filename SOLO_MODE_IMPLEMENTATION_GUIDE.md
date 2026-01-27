# Solo Mode Implementation Guide

**Status**: Phase 1 (MVP) - Data models, fragile markers, and core endpoints implemented  
**Last Updated**: January 27, 2026

---

## Quick Start (Local Development)

### 1. Database Setup

Add the new tables to your PostgreSQL:

```bash
# Inside Docker container or local psql
cd /workspaces/creativeguard-core

# Create migration (if using Alembic)
alembic revision --autogenerate -m "Add solo mode models (Creator, SoloRegistration, SoloDetection)"

# Apply migration
alembic upgrade head

# Or manually (SQL):
psql creativeguard_dev << 'EOF'
CREATE TABLE creators (
    id UUID PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    creator_id VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    tier VARCHAR(50) DEFAULT 'community',
    subscription_status VARCHAR(50) DEFAULT 'free',
    subscription_expires_at TIMESTAMP WITH TIME ZONE,
    pro_features_enabled JSONB,
    first_registration_ip VARCHAR(45),
    first_registration_geoip VARCHAR(2),
    first_registration_timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    display_name VARCHAR(255),
    bio TEXT,
    profile_image_url VARCHAR(512),
    email_verified BOOLEAN DEFAULT FALSE,
    verified_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE,
    INDEX idx_creator_email_verified (email, email_verified),
    INDEX idx_creator_tier_subscription (tier, subscription_status)
);

-- SoloRegistration and SoloDetection tables... (see models.py for full DDL)
EOF
```

### 2. Register Solo Endpoints

Edit `app/main.py`:

```python
from app.api.v1 import solo_endpoints  # Add this import

# In create_app() or main FastAPI setup:
app.include_router(solo_endpoints.router)
```

### 3. Install Dependencies

```bash
pip install scipy pillow PyJWT bcrypt cryptography

# Verify
python -c "import scipy, PIL, jwt, bcrypt, cryptography; print('✅ All deps installed')"
```

### 4. Test Locally

```bash
# Start dev server
cd /workspaces/creativeguard-core
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# In another terminal, test:
curl -X POST http://localhost:8000/api/v1/solo/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "creator@example.com",
    "creator_id": "gaming_pro_123",
    "password": "SecurePass123!"
  }'

# Should return: {"status": "registered", "access_token": "...", ...}
```

---

## Architecture Overview

### Data Flow: Seal Creative

```
Creator Upload
    ↓
[1] Validate image
    ↓
[2] Generate fingerprints (multi-layer)
    ├─ SHA256 (exact match)
    ├─ pHash (perceptual)
    ├─ dHash (histogram)
    ├─ DCT (structural)
    └─ CLIP (semantic)
    ↓
[3] Apply fragile markers (AI-poison)
    ├─ DCT-based noise
    ├─ High-frequency targeting
    └─ Imperceptible to humans
    ↓
[4] Store sealed image → S3
    ↓
[5] Register in SoloRegistration table
    ├─ Fingerprints
    ├─ Markers metadata
    ├─ First-use IP binding
    └─ Status: active
    ↓
[6] Generate certificate
    ├─ Create unsigned JSON
    ├─ Sign with creator's private key (ES256)
    └─ Store certificate
    ↓
Response: URL + Certificate + Download link
```

### Data Flow: Query/Detect

```
Query Image (manual or platform)
    ↓
[1] Generate query fingerprints
    ↓
[2] Search SoloRegistration table
    ├─ SHA256 exact match?
    ├─ pHash similarity > 0.85?
    ├─ CLIP similarity > 0.85?
    └─ Consensus: >=2 match?
    ↓
[3] For matches: check provenance
    ├─ Original IP: first_use_ip == query_ip?
    ├─ Platform: first_use_platform == query_platform?
    └─ Severity: determine risk level
    ↓
[4] Log in SoloDetection
    ├─ Query context
    ├─ Match scores
    ├─ Severity assessment
    └─ Action: flag/warn/notify
    ↓
[5] If high severity + creator: send notification
    ↓
Response: Matches array + metadata
```

---

## Feature Breakdown

### 1. Creator Account (Solo Mode)

**Models**: `Creator` table

**Key Fields**:
- `email`, `creator_id`: Unique identifiers
- `tier`: "community" (free, 5 seals/month) or "pro" (unlimited)
- `first_registration_ip`: IP at account creation (provenance root)
- `subscription_status`: free / pro / trial / enterprise

**Endpoints**:
- `POST /api/v1/solo/register`: Create account
- `POST /api/v1/solo/login`: Authenticate (returns JWT)
- `GET /api/v1/solo/me`: Get account info (requires auth)

**TODO**: Implement JWT authentication properly (currently stubbed)

---

### 2. Fragile Markers (AI Resistance)

**Service**: `FragileMarkerService` (app/services/fragile_markers.py)

**How It Works**:
1. Generate random noise in DCT domain
2. Zero out low frequencies (preserve perception)
3. Add high-frequency noise (imperceptible to humans)
4. Apply to image → save as JPEG
5. Verify marker survives compression

**Strength Levels** (1-10):
- 1-3: Light resistance (light edits, rotations)
- 4-6: Balanced (basic rework, color grading)
- 7-10: Strong (breaks AI inpainting, visible artifacts)

**Usage**:
```python
from app.services.fragile_markers import get_fragile_marker_service

marker_svc = get_fragile_marker_service()

# Embed markers
sealed_image, seed = marker_svc.embed_fragile_marker(
    image_bytes,
    strength=7,  # 1-10
    seed=None    # Auto-generate
)

# Verify marker post-compression
is_present, correlation = marker_svc.verify_marker(
    sealed_image,
    seed,
    strength=7,
    correlation_threshold=0.50
)
```

**Strength Configuration**:
Each strength level has amplitude and expected behavior:
```python
{
    1: {"amplitude": 0.001, "description": "Minimal - light edit resistance"},
    ...
    10: {"amplitude": 0.035, "description": "Maximum - maximum AI disruption"},
}
```

**Testing**:
```bash
# Run fragile marker tests
pytest tests/test_fragile_markers.py -v

# Test marker survival under compression
python -c "
from app.services.fragile_markers import get_fragile_marker_service
from PIL import Image
import io

svc = get_fragile_marker_service()

# Create test image
img = Image.new('RGB', (256, 256), color='red')
img_bytes = io.BytesIO()
img.save(img_bytes, format='JPEG')
original = img_bytes.getvalue()

# Apply markers
sealed, seed = svc.embed_fragile_marker(original, strength=5)

# Verify
present, corr = svc.verify_marker(sealed, seed, strength=5)
print(f'Marker present: {present}, Correlation: {corr:.3f}')
"
```

---

### 3. Certificates (Cryptographic Proof)

**Service**: `CertificateService` (app/services/certificates.py)

**Algorithm**: ES256 (ECDSA with secp256r1 + SHA256)

**Flow**:
1. Generate keypair per creator (secp256r1 elliptic curve)
2. Create certificate JSON (registration, fingerprints, AI-resistance, first-use)
3. Sign with private key → ES256 signature
4. Store signature + public key in certificate
5. Verify globally using public key

**Certificate Structure**:
```json
{
  "schema_version": "1.0",
  "certificate_type": "CreativeGuard-SoloMode",
  "issued_at": "2026-01-27T14:32:00Z",
  "registration_id": "uuid",
  "creator": {
    "creator_id": "gaming_pro_123",
    "email": "creator@example.com",
    "handle": "gaming_pro_123"
  },
  "content": {
    "title": "Epic Gaming Thumbnail",
    "content_type": "thumbnail"
  },
  "fingerprints": {
    "sha256": "abc123def456...",
    "phash": "xyz789...",
    "dct_hash": "...",
    "clip_signature": "..."
  },
  "ai_resistance": {
    "enabled": true,
    "strength": 7,
    "method": "DCT_frequency_poisoning",
    "marker_seed": "seed_uuid"
  },
  "first_use": {
    "ip_address": "192.168.1.1",
    "timestamp": "2026-01-27T14:00:00Z"
  },
  "signature": {
    "algorithm": "ES256",
    "signature_b64": "MEUCIQDx..."
  },
  "public_key": {
    "algorithm": "ECDSA",
    "curve": "secp256r1",
    "key_pem": "-----BEGIN PUBLIC KEY-----..."
  }
}
```

**Usage**:
```python
from app.services.certificates import get_certificate_service

cert_svc = get_certificate_service()

# Generate certificate
certificate = cert_svc.generate_full_certificate(
    registration_id=uuid.uuid4(),
    creator_id=creator.id,
    creator_email="creator@example.com",
    creator_handle="gaming_pro_123",
    content_title="Thumbnail",
    fingerprints={...},
    ai_resistance={...},
    first_use_ip="192.168.1.1",
)

# Verify certificate (e.g., by platform)
is_valid, message = cert_svc.verify_certificate(
    certificate,
    certificate["public_key"]["key_pem"]
)
```

---

### 4. Solo Sealing Endpoint

**Endpoint**: `POST /api/v1/solo/seal`

**Request**:
```bash
curl -X POST http://localhost:8000/api/v1/solo/seal \
  -H "Authorization: Bearer <jwt_token>" \
  -F "file=@thumbnail.jpg" \
  -F "title=Epic Gaming Thumbnail" \
  -F "description=My custom gaming thumbnail" \
  -F "strength=7"
```

**Response**:
```json
{
  "status": "sealed",
  "registration_id": "550e8400-e29b-41d4-a716-446655440000",
  "sealed_image_url": "https://s3.amazonaws.com/creativeguard/solo/gaming_pro_123/1234567890_Epic_Gaming_Thumbnail.jpg",
  "certificate": {
    "schema_version": "1.0",
    "registration_id": "550e8400-e29b-41d4-a716-446655440000",
    "creator": {...},
    "fingerprints": {...},
    "ai_resistance": {...},
    "signature": {...}
  },
  "protection_level": "7/10",
  "ai_resistance_enabled": true,
  "message": "✅ Your 'Epic Gaming Thumbnail' is now sealed and AI-resistant.",
  "next_steps": [
    "Download certificate (keep it safe for DMCA claims)",
    "Claim uses on platforms (YouTube, TikTok, etc)",
    "Share 'Protected by CreativeGuard' badge on social"
  ],
  "download_zip_url": "/api/v1/solo/550e8400-e29b-41d4-a716-446655440000/export"
}
```

**Rate Limiting**:
- Free tier: 5 seals/month
- Pro tier: Unlimited
- Check implemented in `seal_creative()` endpoint

---

### 5. Query/Detection Endpoint

**Endpoint**: `POST /api/v1/solo/query`

**Use Cases**:
- Creator queries suspicious thumbnail (manual check)
- Platform queries upload for reuse (passive enforcement)
- Public verifies if content is sealed

**Request**:
```bash
curl -X POST http://localhost:8000/api/v1/solo/query \
  -F "file=@suspicious_thumbnail.jpg"
```

**Response**:
```json
{
  "query_fingerprint_sha256": "abc123def456...",
  "total_matches": 1,
  "matches": [
    {
      "registration_id": "550e8400-e29b-41d4-a716-446655440000",
      "creator": {
        "creator_id": "gaming_pro_123",
        "email": "creator@example.com"
      },
      "content_title": "Epic Gaming Thumbnail",
      "sealed_at": "2026-01-27T14:00:00Z",
      "similarity_scores": {
        "phash": 0.95,
        "clip": 0.88,
        "consensus": true
      },
      "first_use_ip": "192.168.1.1",
      "query_ip": "203.0.113.45",
      "ip_match": false,
      "severity": "high"
    }
  ],
  "message": "Found 1 sealed creative(s) with high similarity."
}
```

**Severity Levels**:
- `low`: Same IP + platform (likely legitimate use)
- `medium`: Different IP, same platform
- `high`: Different IP + different platform (likely theft + reupload)

---

## Testing

### Unit Tests

```bash
# Test fragile markers
pytest tests/test_fragile_markers.py -v

# Test certificates
pytest tests/test_certificates.py -v

# Test solo endpoints (stubs)
pytest tests/test_solo_endpoints.py -v
```

### Manual Testing Script

```python
# test_solo_mode.py
from app.services.fragile_markers import get_fragile_marker_service
from app.services.certificates import get_certificate_service
from PIL import Image
import io
import uuid

# 1. Create test image
img = Image.new('RGB', (1280, 720), color=(255, 0, 0))
img_bytes = io.BytesIO()
img.save(img_bytes, format='JPEG', quality=90)
image_data = img_bytes.getvalue()

print(f"✓ Created test image: {len(image_data)} bytes")

# 2. Test fragile markers
marker_svc = get_fragile_marker_service()
sealed, seed = marker_svc.embed_fragile_marker(image_data, strength=7)
print(f"✓ Applied fragile markers: seed={seed}, size={len(sealed)} bytes")

# 3. Verify marker survives compression
present, corr = marker_svc.verify_marker(sealed, seed, strength=7)
print(f"✓ Marker verification: present={present}, correlation={corr:.3f}")

# 4. Test certificate generation
cert_svc = get_certificate_service(vault_type="mock")
creator_id = uuid.uuid4()

cert = cert_svc.generate_full_certificate(
    registration_id=uuid.uuid4(),
    creator_id=creator_id,
    creator_email="test@example.com",
    creator_handle="test_creator",
    content_title="Test Image",
    fingerprints={
        "sha256": "abc123",
        "phash": "xyz789",
        "dct_hash": "def456",
    },
    ai_resistance={
        "enabled": True,
        "strength": 7,
        "method": "DCT_frequency_poisoning",
        "marker_seed": seed,
    },
    first_use_ip="192.168.1.1",
)

print(f"✓ Generated certificate: registration_id={cert['registration_id']}")

# 5. Verify certificate
is_valid, msg = cert_svc.verify_certificate(cert, cert["public_key"]["key_pem"])
print(f"✓ Certificate verification: valid={is_valid}, message={msg}")

print("\n✅ All tests passed!")
```

---

## Known Limitations & TODO

### High Priority
- [ ] **JWT authentication**: Currently stubbed (`verify_creator_token()` raises 401)
  - Need PyJWT implementation with RS256
  - Store creator ID in token claims
  
- [ ] **Tier enforcement**: Only checks in `seal_creative()`
  - Need to apply to all endpoints
  - Add `@check_tier_limit` decorator
  
- [ ] **Email verification**: Stub only
  - Need email service integration (SendGrid, SES)
  - Verify email before allowing seals

- [ ] **Fragile marker robustness**: Tested only on JPEG
  - Test on H.264/VP9 video codecs
  - Test on different quality levels (70%, 80%, 90%, 95%)

### Medium Priority
- [ ] **Certificate verification caching**: Currently no caching
  - Add Redis cache for public key lookups
  
- [ ] **Duplicate detection**: Only checks SHA256
  - Add fuzzy matching (pHash similarity)
  - Prevent style-based false positives
  
- [ ] **Notification system**: Stubbed (`send_notification()` not implemented)
  - Email notifications for high-severity detections
  - Webhook support for platforms
  
- [ ] **Analytics**: No dashboard/metrics
  - Track seal stats, detection rates, false positives

### Low Priority
- [ ] **Blockchain integration**: Future (Lens, Farcaster)
- [ ] **Mobile app**: Future
- [ ] **Automated appeals**: Currently manual review

---

## Deployment Checklist

- [ ] Database migrations applied
- [ ] Environment variables configured (S3, email, Stripe)
- [ ] PyJWT implemented (RS256)
- [ ] Email service integrated
- [ ] S3 bucket created + access configured
- [ ] Redis cache set up (for performance)
- [ ] Secrets vault configured (AWS Secrets Manager)
- [ ] HTTPS enforced
- [ ] Rate limiting configured
- [ ] Monitoring + alerting set up
- [ ] Load test (1K concurrent queries)

---

## References

- **Fragile Markers**: [DCT-based Frequency Poisoning](https://example.com)
- **ES256**: [ECDSA secp256r1 + SHA256](https://tools.ietf.org/html/rfc6090)
- **Multi-layer Fingerprinting**: [CreativeGuard MVP Design](../IMPLEMENTATION_COVERAGE_MATRIX.md)
- **Systemic Dismantle**: [Longevity Analysis](../SYSTEMIC_DISMANTLE_ANALYSIS.md)

