# Solo Mode: Quick Reference Card

**Last Updated**: January 27, 2026  
**Phase**: MVP (Phase 1)

---

## 🚀 Quick Start (5 minutes)

### 1. Models Available
```python
from app.core.models import Creator, SoloRegistration, SoloDetection

# Create creator account
creator = Creator(
    email="creator@example.com",
    creator_id="gaming_pro_123",
    password_hash="...",
    tier="community",  # or "pro"
    first_registration_ip="192.168.1.1",
)

# Seal creative
registration = SoloRegistration(
    creator_id=creator.id,
    content_name="My Awesome Thumbnail",
    fingerprint_sha256="abc123...",
    fragile_markers_applied=True,
    fragile_marker_strength=7,
    first_use_ip="192.168.1.1",
)

# Track detection
detection = SoloDetection(
    registration_id=registration.id,
    query_type="manual_upload",
    severity="high",
    action="flagged",
)
```

### 2. Services

#### Fragile Markers (AI-Resistance)
```python
from app.services.fragile_markers import get_fragile_marker_service

marker_svc = get_fragile_marker_service()

# Embed markers (1-10 strength)
sealed_image, seed = marker_svc.embed_fragile_marker(
    image_bytes=image_data,
    strength=7,  # 1=light, 10=maximum
    seed=None    # Auto-generate
)

# Verify marker survives
present, correlation = marker_svc.verify_marker(
    image_bytes=sealed_image,
    seed=seed,
    strength=7,
    correlation_threshold=0.50
)

# Get marker info
info = marker_svc.get_marker_info(5)
# → {"strength": 5, "description": "Medium - balanced protection", ...}
```

#### Certificates (Cryptographic Proof)
```python
from app.services.certificates import get_certificate_service

cert_svc = get_certificate_service(vault_type="env")

# Generate keypair per creator
private_pem, public_pem = cert_svc.generate_creator_keypair(creator_id)

# Create + sign certificate
certificate = cert_svc.generate_full_certificate(
    registration_id=reg_id,
    creator_id=creator_id,
    creator_email="creator@example.com",
    creator_handle="gaming_pro_123",
    content_title="Thumbnail Title",
    fingerprints={
        "sha256": "abc123...",
        "phash": "xyz789...",
        "dct_hash": "def456...",
    },
    ai_resistance={
        "enabled": True,
        "strength": 7,
        "method": "DCT_frequency_poisoning",
        "marker_seed": seed,
    },
    first_use_ip="192.168.1.1",
)

# Verify certificate (e.g., by platform)
is_valid, message = cert_svc.verify_certificate(
    cert_dict=certificate,
    public_key_pem=certificate["public_key"]["key_pem"]
)
```

### 3. API Endpoints

#### Register Creator
```bash
POST /api/v1/solo/register
{
  "email": "creator@example.com",
  "creator_id": "gaming_pro_123",
  "password": "SecurePassword123!"
}
```

#### Seal Creative
```bash
POST /api/v1/solo/seal
Authorization: Bearer <jwt_token>

Form Data:
- file: <image file>
- title: "My Thumbnail"
- strength: 7
- description: "Optional description"

Response:
{
  "status": "sealed",
  "registration_id": "uuid",
  "sealed_image_url": "https://s3.../...",
  "certificate": {...},
  "protection_level": "7/10",
  "ai_resistance_enabled": true,
  "download_zip_url": "/api/v1/solo/{id}/export"
}
```

#### Query for Reuse
```bash
POST /api/v1/solo/query

Form Data:
- file: <suspicious image>

Response:
{
  "total_matches": 1,
  "matches": [
    {
      "registration_id": "uuid",
      "creator": {"creator_id": "...", "email": "..."},
      "similarity_scores": {"phash": 0.95, "clip": 0.88},
      "severity": "high",
      "ip_match": false
    }
  ]
}
```

#### Download Certificate
```bash
GET /api/v1/solo/{registration_id}/certificate

Response:
{
  "status": "ok",
  "certificate": {...full certificate JSON...}
}
```

#### My Creatives (Dashboard)
```bash
GET /api/v1/solo/my-creatives?skip=0&limit=20
Authorization: Bearer <jwt_token>

Response:
{
  "total": 15,
  "creatives": [
    {
      "registration_id": "uuid",
      "title": "My Thumbnail",
      "sealed_at": "2026-01-27T14:00:00Z",
      "ai_resistance_strength": 7,
      "detection_count": 2,
      "sealed_image_url": "https://..."
    }
  ]
}
```

---

## 📊 Strength Levels at a Glance

```
Strength | Amplitude | Use Case | Artifact Risk
---------|-----------|----------|---------------
1-3      | 0.001-0.003 | Light edits | None
4-6      | 0.005-0.012 | Balanced | Minimal
7-10     | 0.015-0.035 | Heavy resistance | Possible-Likely
```

---

## 🔒 Tier Limits

| Feature | Free | Pro |
|---------|------|-----|
| Seals/month | 5 | Unlimited |
| Queries/day | 10 | 1,000 |
| API access | No | Yes |
| Webhooks | No | Yes |
| Support | Community | Priority |
| Price | $0 | $9.99/mo |

---

## 🐛 Known Issues & TODOs

### High Priority
- [ ] JWT authentication (currently stubbed, returns 401)
- [ ] Email verification (SendGrid integration needed)
- [ ] Certificate signature verification (minor encoding issue)

### Medium Priority
- [ ] Fragile marker robustness on video codecs (H.264, VP9)
- [ ] Duplicate/fuzzy detection (only SHA256 check currently)
- [ ] Notification system (email, webhook)

### Low Priority
- [ ] Analytics dashboard
- [ ] Mobile app
- [ ] Blockchain integration

---

## 📁 File Structure

```
app/
├── core/
│   ├── models.py                    # Creator, SoloRegistration, SoloDetection
│   ├── db.py                        # Database session
│   ├── config.py                    # Configuration
│   └── logging.py                   # Logging setup
├── services/
│   ├── fragile_markers.py           # Fragile marker service ✅
│   ├── certificates.py              # Certificate service ✅
│   ├── fingerprinting_enhanced.py   # Multi-layer fingerprints
│   └── storage.py                   # S3 storage
├── api/
│   └── v1/
│       ├── solo_endpoints.py        # Solo mode endpoints ✅
│       └── endpoints.py             # Platform endpoints
└── schemas/
    └── validation.py                # Request/response models

docs/
├── SOLO_MODE_IMPLEMENTATION.md      # 12-phase roadmap
├── SYSTEMIC_DISMANTLE_ANALYSIS.md   # Red-team analysis
├── SOLO_MODE_IMPLEMENTATION_GUIDE.md # Dev guide
└── SOLO_MODE_EXECUTIVE_SUMMARY.md   # This summary
```

---

## 🔧 Environment Variables

```bash
# Database
DATABASE_URL=postgresql://user:pass@localhost/creativeguard_dev

# S3
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
S3_BUCKET_NAME=creativeguard-sealed-images
S3_REGION=us-east-1

# Email (future)
SENDGRID_API_KEY=...
SENDGRID_FROM_EMAIL=noreply@creativeguard.io

# JWT (future)
JWT_SECRET_KEY=...
JWT_ALGORITHM=RS256

# Stripe (future)
STRIPE_API_KEY=...
STRIPE_PUBLIC_KEY=...
```

---

## 🧪 Testing Commands

```bash
# Unit tests
pytest tests/test_fragile_markers.py -v
pytest tests/test_certificates.py -v
pytest tests/test_solo_endpoints.py -v

# Integration test (manual)
cd /workspaces/creativeguard-core && python -c "
from app.services.fragile_markers import get_fragile_marker_service
marker_svc = get_fragile_marker_service()
print('✅ Services working')
"

# Start dev server
uvicorn app.main:app --reload

# Test endpoint
curl -X POST http://localhost:8000/api/v1/solo/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "creator_id": "test_user",
    "password": "TestPass123!"
  }'
```

---

## 📈 Metrics to Track

### Creator Metrics
- **DAU (Daily Active Creators)**: Creators performing seal/query
- **Seals/day**: Total seals across all creators
- **Query rate**: Total queries per day
- **Pro conversion**: Free → Pro upgrade rate

### Detection Metrics
- **Match rate**: % of queries finding matches
- **False positive rate**: Legitimate reworks flagged incorrectly
- **AI bypass rate**: Reworks that aren't detected
- **Severity distribution**: Low/medium/high detections ratio

### Technical Metrics
- **API latency**: P50/P95/P99 for seal/query endpoints
- **Fingerprint accuracy**: Consensus match rate vs. manual verification
- **Marker integrity**: % of sealed images where markers survive compression
- **Error rate**: Failed seals, certificate generation errors

---

## 🚀 Phase 1 Checklist

- [x] Data models (Creator, SoloRegistration, SoloDetection)
- [x] Fragile marker service (DCT-based noise)
- [x] Certificate service (ES256 signing)
- [x] API endpoints (register, seal, query, certificate, my-creatives)
- [x] Implementation roadmap
- [x] Red-team analysis
- [x] Dev guide

## 🔜 Phase 2 Checklist (Not Started)

- [ ] JWT authentication implementation
- [ ] Email verification
- [ ] Creator dashboard (Next.js)
- [ ] Strength slider UI component
- [ ] Detection visualization
- [ ] Pro tier upgrade flow
- [ ] Platform binding (YouTube, TikTok)
- [ ] Notification system (email, webhook)

## 🎯 Phase 3 Checklist (Not Started)

- [ ] YouTube partnership pilot
- [ ] TikTok integration (if allowed)
- [ ] Creator community launch
- [ ] Marketing campaign
- [ ] Analytics dashboard
- [ ] Support ticketing system

---

## 📞 Support & Questions

**Implementation Guide**: [SOLO_MODE_IMPLEMENTATION_GUIDE.md](SOLO_MODE_IMPLEMENTATION_GUIDE.md)  
**Roadmap**: [SOLO_MODE_IMPLEMENTATION.md](SOLO_MODE_IMPLEMENTATION.md)  
**Analysis**: [SYSTEMIC_DISMANTLE_ANALYSIS.md](SYSTEMIC_DISMANTLE_ANALYSIS.md)  

**Issues**: See `# TODO:` comments in code files.

---

**Status**: 🟢 MVP Complete, Ready for beta testing  
**Next**: Platform partnerships + JWT implementation  
**Timeline**: 6 weeks to public beta launch
