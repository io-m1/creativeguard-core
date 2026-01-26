# CreativeGuard Core - Production Infrastructure

**Version:** 0.1.0 (MVP)  
**Status:** Production-Ready Blueprint with MVP Endpoints

A distributed, scalable thumbnail ownership validation platform. Protects creator content from unauthorized reuse through multi-layer cryptographic fingerprinting, intelligent caching, and tiered enforcement policies.

## Overview

CreativeGuard Core is a FastAPI-based microservice that validates thumbnails against registered protected content. It combines:

- **Multi-layer fingerprinting**: SHA256, perceptual hashing (pHash/dHash), structural (DCT), and semantic (CLIP) similarity
- **Consensus-based decision making**: Blocks only when ≥3 fingerprinting layers agree above threshold
- **Platform-integrated validation**: Real-time validation for YouTube, TikTok, and other platforms
- **Scalable architecture**: Horizontal scaling with stateless workers, Redis caching, and PostgreSQL persistence
- **Audit-first design**: Immutable decision logs, traceable evidence, and appeals support

## Architecture

```
Platforms (YouTube, TikTok, etc.)
        ↓ (mutual TLS + API key auth)
Load Balancer → API Gateway (rate limiting, auth)
        ↓
Validation Service (FastAPI async)
        ├→ Fingerprinting (multi-layer consensus)
        ├→ PostgreSQL (registrations, audit logs)
        ├→ Redis (caching, rate limits)
        ├→ Vector DB (future: Pinecone similarity)
        └→ Celery (async: evidence storage, appeals)
        ↓
Response → Platform (ALLOW/WARN/BLOCK/REVIEW + evidence)
```

## Quick Start

### Prerequisites

- Python 3.12+
- PostgreSQL 14+
- Redis 7+
- Docker + Docker Compose (optional)

### Development Setup

1. **Clone and setup environment:**

```bash
cd /workspaces/creativeguard-core
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install poetry
poetry install
```

2. **Configure environment:**

```bash
cp .env.example .env
# Edit .env with your settings:
#   DB_HOST, DB_PASSWORD
#   REDIS_HOST
#   S3_ACCESS_KEY_ID, S3_SECRET_ACCESS_KEY (if using S3)
```

3. **Initialize database:**

```bash
python -c "from app.core.db import init_db; init_db()"
```

4. **Start services:**

```bash
# Terminal 1: FastAPI server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Celery worker (for background tasks)
celery -A app.tasks.celery worker --loglevel=info

# Terminal 3: Celery beat (for scheduled tasks)
celery -A app.tasks.celery beat --loglevel=info
```

5. **Verify API:**

```bash
curl http://localhost:8000/health
curl http://localhost:8000/docs  # OpenAPI documentation
```

### Docker Deployment

```bash
# Build and run with Docker Compose
docker-compose up -d

# Logs
docker-compose logs -f api
docker-compose logs -f worker
```

See [docker-compose.yml](docker-compose.yml) for complete setup.

## API Endpoints

### POST /api/v1/validate

Validate a thumbnail against registered content.

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/validate \
  -H "X-Platform: youtube" \
  -H "X-API-Key: yt-secret-key-prod" \
  -H "Content-Type: application/json" \
  -d '{
    "thumbnail_bytes": "iVBORw0KGgoAAAANS...",  # base64-encoded
    "mime_type": "image/jpeg",
    "size_bytes": 45123,
    "platform": "youtube",
    "uploader_platform_id": "UC_x5XG1OV2P6uZZ5FSM9Ttw",
    "video_id": "dQw4w9WgXcQ"
  }'
```

**Response (BLOCK example):**
```json
{
  "action": "BLOCK",
  "confidence": 0.98,
  "matched_registration_id": "550e8400-e29b-41d4-a716-446655440000",
  "similarity_scores": {
    "exact": true,
    "perceptual": 0.99,
    "structural": 0.96,
    "semantic": 0.97,
    "overall": 0.98
  },
  "evidence": {
    "match_type": "exact_hash_match",
    "registration_id": "550e8400-e29b-41d4-a716-446655440000",
    "license_type": "single-use"
  },
  "request_id": "req_abc123xyz",
  "timestamp": "2024-01-26T10:30:00Z"
}
```

**Actions:**
- `ALLOW`: No match found, content is original
- `WARN`: Perceptual match detected (0.85-0.95 similarity)
- `BLOCK`: High confidence match (>0.95 similarity, multi-layer consensus)
- `REVIEW`: Match detected but insufficient consensus for block

### POST /api/v1/register

Register a thumbnail as protected content (call after ALLOW decision).

**Request:**
```bash
curl -X POST http://localhost:8000/api/v1/register \
  -H "X-Platform: youtube" \
  -H "X-API-Key: yt-secret-key-prod" \
  -H "Content-Type: application/json" \
  -d '{
    "thumbnail_bytes": "iVBORw0KGgoAAAANS...",
    "mime_type": "image/jpeg",
    "size_bytes": 45123,
    "platform": "youtube",
    "uploader_platform_id": "UC_x5XG1OV2P6uZZ5FSM9Ttw",
    "video_id": "dQw4w9WgXcQ",
    "license_type": "single-use",
    "title": "My Original Content",
    "description": "Original video thumbnail"
  }'
```

**Response:**
```json
{
  "registration_id": "550e8400-e29b-41d4-a716-446655440000",
  "fingerprint_sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
  "platform": "youtube",
  "video_id": "dQw4w9WgXcQ",
  "license_type": "single-use",
  "status": "active",
  "registered_at": "2024-01-26T10:30:00Z",
  "storage_url": "https://s3.amazonaws.com/creativeguard-private/550e8400-e29b-41d4-a716-446655440000/thumbnail.jpg?..."
}
```

### GET /health

System health check (no authentication required).

```bash
curl http://localhost:8000/health
```

## Configuration

### Environment Variables

See [.env.example](.env.example) for all options. Key settings:

```bash
# Authentication
SECURITY_API_KEY_SECRET=your-secret-key
SECURITY_REQUIRE_MUTUAL_TLS=false

# Database
DB_HOST=localhost
DB_USER=creativeguard
DB_PASSWORD=secure-password

# Redis
REDIS_HOST=localhost
REDIS_PORT=6379

# S3 Storage
S3_ACCESS_KEY_ID=your-access-key
S3_SECRET_ACCESS_KEY=your-secret-key
S3_BUCKET_NAME=creativeguard-thumbnails

# Fingerprinting Thresholds
FINGERPRINTING_PHASH_THRESHOLD=0.95
FINGERPRINTING_SEMANTIC_THRESHOLD=0.90
```

### Platform Policies

Configure enforcement thresholds per platform via database:

```sql
INSERT INTO platform_policies (
  platform,
  version,
  block_threshold,
  warn_threshold,
  enforcement_mode,
  contact_email
) VALUES (
  'youtube',
  1,
  0.95,
  0.85,
  'standard',
  'partners@creativeauthority.com'
);
```

## Database Schema

### registrations
- Stores original protected thumbnails with fingerprints
- Indexed on SHA256 for fast exact-match lookups
- Includes license type and usage tracking

### decisions_audit
- Immutable append-only audit log of all validations
- Complete evidence and similarity scores
- Indexed for compliance queries

### appeals
- Dispute resolution workflow
- Two-tiered: ML-assisted + human review
- Transparent resolution tracking

### platform_policies
- Per-platform enforcement configuration
- Rate limiting, thresholds, whitelists
- Versioned for audit trail

### validation_cache
- Recent validation results for performance
- TTL-managed, auto-cleanup

## Security

### Authentication
- **X-Platform** header: Platform identifier (youtube, tiktok, etc.)
- **X-API-Key** header: Scoped API key (in production: loaded from Vault)
- All keys verified before processing

### Rate Limiting
- Redis-based token bucket per platform/IP
- Configurable limits with burst capacity
- Returns 429 when exceeded

### Input Validation
- Strict Pydantic models with allowlists
- Max thumbnail size: 10MB
- Allowed MIME types only: image/jpeg, image/png, image/webp
- Null byte filtering

### Data Protection
- Thumbnails stored encrypted in private S3 buckets
- Signed URLs with 1-hour expiry
- PII minimalism: only platform-provided IDs stored
- All decisions immutably logged

### Audit & Compliance
- Structured JSON logging
- Request correlation IDs
- IP hashing (anonymization)
- Evidence storage for disputes
- GDPR/CCPA-ready data minimization

## Performance Optimization

### Caching
- **Redis validation cache**: 1-hour TTL on recent decisions
- **Database indexes**: SHA256, perceptual hashes, status
- **Lazy CLIP loading**: ML model loaded only when needed

### Scalability
- **Stateless workers**: Horizontal scaling with load balancer
- **Async processing**: Heavy operations (evidence storage, appeals) via Celery
- **Connection pooling**: SQLAlchemy with 20 max connections
- **Batch similarity search**: Limits to 100 registrations per query

### Latency Targets
- **Cache hit**: <10ms
- **Exact match (database)**: <50ms
- **Similarity search**: <100ms
- **Overall validation**: <200ms (99th percentile)

## Development

### Project Structure

```
app/
├── main.py                 # FastAPI application entry point
├── api/v1/endpoints.py    # Validation & registration endpoints
├── core/
│   ├── config.py          # Configuration management (Pydantic Settings)
│   ├── models.py          # SQLAlchemy ORM models
│   ├── db.py              # Database session & initialization
│   └── logging.py         # Structured logging & metrics
├── schemas/validation.py  # Request/response Pydantic models
├── services/
│   ├── fingerprinting.py  # Multi-layer fingerprinting engine
│   ├── security.py        # Auth, rate limiting, validation
│   └── validation.py      # Core validation orchestration
└── tasks/celery.py        # Background task definitions
```

### Testing

```bash
# Run tests
pytest tests/ -v

# Coverage
pytest tests/ --cov=app

# Integration tests (with real services)
pytest tests/integration/ -v -m integration
```

### Code Quality

```bash
# Format code
black app/

# Lint
flake8 app/ --max-line-length=100

# Type checking
mypy app/
```

## Deployment

### Production Checklist

- [ ] Configure mutual TLS (SECURITY_REQUIRE_MUTUAL_TLS=true)
- [ ] Set strong API keys (SECURITY_API_KEY_SECRET)
- [ ] Enable Sentry error tracking (OBSERVABILITY_SENTRY_DSN)
- [ ] Configure S3 credentials and encryption
- [ ] Setup PostgreSQL with backups
- [ ] Deploy with Kubernetes for auto-scaling
- [ ] Configure platform-specific policies
- [ ] Setup appeals review dashboard
- [ ] Monitor metrics: validation latency, cache hit rate, error rate
- [ ] Implement automated retraining on evasion attempts

### Kubernetes Deployment

See [k8s/](k8s/) for Helm charts:

```bash
helm install creativeguard ./k8s/creativeguard \
  --values ./k8s/values-prod.yaml
```

### Monitoring

**Prometheus metrics endpoint:** `/metrics:8001`

Key metrics:
- `validation_requests_total`: Total validations
- `validation_allow_total`, `_warn_total`, `_block_total`: Decision counts
- `validation_latency_avg_ms`: Average latency
- `cache_hit_rate`: Cache effectiveness
- `database_errors_total`: Error tracking

## Roadmap (Post-MVP)

### Phase 2: Vector DB Integration
- Pinecone/Weaviate for semantic similarity at scale
- CLIP embeddings stored and indexed
- Sub-100ms similarity search for 500M+ registrations

### Phase 3: Appeals Dashboard
- Creator-facing dispute submission UI
- Admin dashboard for reviews
- ML-assisted confidence scoring
- Transparent resolution tracking

### Phase 4: Advanced Features
- Blockchain anchoring for high-value content
- Adversarial retraining pipeline
- Cross-platform thumbnail linking
- Creator reputation system

### Phase 5: Enterprise Features
- Custom ML models per platform
- Advanced reporting and analytics
- API webhooks and callbacks
- SLA monitoring and guarantees

## Contributing

This infrastructure is open-source and welcomes contributions. Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

CreativeGuard Core is licensed under the AGPL-3.0 License. See [LICENSE](LICENSE) for details.

## Support

- **Documentation**: https://docs.creativeguard.io
- **Issues**: https://github.com/io-m1/creativeguard-core/issues
- **Email**: support@creativeauthority.com

## Team

Developed by the CreativeGuard team using the APEX Development Protocol v2.0.0 for production-grade software engineering.
