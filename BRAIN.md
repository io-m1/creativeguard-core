# CreativeGuard Infrastructure Architecture  
**Version:** Production-Ready Blueprint (Based on v2.1 Design)  
**Purpose:** Platform-integrated thumbnail ownership protection with upload-time validation, tiered enforcement, flexible licensing, and scalable similarity detection.

This architecture is structured using the **APEX Development Protocol v2.0.0**. All design decisions prioritize security, scalability, maintainability, and ethical enforcement of creator rights.

## [REQUIREMENTS]

- **Project Type:** Distributed Web API + Background Processing System  
- **Primary Constraints:**  
  - **Security** (primary): Cryptographic integrity of ownership claims, protection against forgery/squatting, PII minimalism  
  - **Scalability/Performance**: Handle 500M+ monthly validations with <100ms latency per request  
  - **Maintainability**: Long-lived infrastructure with clear boundaries and backward-compatible APIs  
  - **Compliance**: GDPR/CCPA (minimal personal data), DMCA-safe evidence generation  

- **Tech Stack:**  
  - Backend: Python 3.12 + FastAPI (high performance, async-ready)  
  - Database: PostgreSQL (structured data) + Pinecone/Weaviate (vector embeddings for similarity)  
  - Cache/Queue: Redis (rate limiting, caching) + Celery (background jobs)  
  - Storage: Secure object storage (e.g., AWS S3 private buckets with signed URLs)  
  - Observability: Sentry (errors), Prometheus/Grafana (metrics), structured logging  
  - Deployment: Docker + Kubernetes (for horizontal scaling)  

- **Security Requirements:**  
  - Platform-to-platform authentication (mutual TLS + API keys)  
  - No storage of full user PII (only platform-provided IDs)  
  - Rate limiting per platform/IP  
  - Audit logging of all decisions  
  - Optional blockchain anchoring for high-value registrations  

## [ANALYZE]

### Domain Mapping
1. **Domain 2: Stable Infrastructure Design** (primary)  
   - Public API consumed by YouTube/TikTok/etc. → must guarantee backward compatibility  
   - Progressive enhancement for new features (e.g., semantic similarity)  

2. **Domain 6: Compositional System Design** (primary)  
   - Microservice-like components: Validation Service, Registry Service, Appeals Service  
   - Single-responsibility endpoints, explicit error handling  

3. **Domain 1 & 3: Performance-Conscious / Data-Oriented** (secondary)  
   - High-throughput validation → cache-friendly data layouts, batched vector queries  

### Security Boundaries
- **Untrusted input**: Thumbnail bytes and metadata from platforms  
- **Trust boundary**: Platform API calls (authenticated via mutual TLS + scoped keys)  
- **Validation points**: Every endpoint (schema validation, rate limiting, auth)  
- **Data flow**: Platform → Validation → (Registry if new) → Response (never trust client-supplied ownership claims)  

### Validation Strategy
- Allowlist-based schema validation (Zod/Pydantic)  
- Multi-layer fingerprinting with consensus requirement  
- All decisions logged immutably (append-only audit table)  

## [DESIGN]

### High-Level Architecture

```
Platforms (YouTube, TikTok, etc.)
        ↓ (mutual TLS + API key)
Load Balancer → API Gateway (rate limiting, auth)
        ↓
Validation Service (FastAPI async endpoints)
        ├→ Fingerprint Generator (perceptual + structural + semantic)
        ├→ Vector DB (Pinecone) ← similarity search
        ├→ PostgreSQL ← exact matches, registrations, licenses
        ├→ Redis ← caching recent validations, rate limits
        └→ Celery ← background: evidence storage, notifications, appeals
        ↓
Response → Platform (allow/warn/block + evidence)
```

### Core Components

1. **Validation Endpoint** (`POST /validate`)
   - Input: thumbnail bytes, uploader_id, platform, video_id  
   - Process:  
     - Generate robust composite fingerprint  
     - Check cache → exact match → return cached decision  
     - Vector + SQL similarity search  
     - Apply tiered enforcement with platform policy  
     - Log decision  
   - Output: action (ALLOW/WARN/BLOCK/REVIEW), confidence, evidence  

2. **Registration Endpoint** (`POST /register` – called only on ALLOW for new content)
   - Securely store thumbnail (private bucket)  
   - Index fingerprint in vector DB  
   - Create registration record with license (default: single-use)  

3. **Appeals Service** (separate endpoint + dashboard)
   - Queue for ML-assisted + human review  
   - Transparent resolution with audit trail  

4. **Platform Policy Management**
   - Dedicated admin API for partners to configure thresholds, whitelists, overrides  

### Data Model (PostgreSQL)

```sql
registrations (
  id UUID PRIMARY KEY,
  fingerprint_sha256 TEXT UNIQUE,               -- exact match
  vector_embedding BYTEA,                        -- for backup
  uploader_platform_id TEXT,                    -- opaque platform ID
  platform TEXT,                                -- youtube/tiktok/etc
  video_id TEXT,
  license_type TEXT DEFAULT 'single-use',       -- single-use/series/brand
  registered_at TIMESTAMPTZ,
  usage_count INTEGER DEFAULT 1,
  status TEXT DEFAULT 'active'                  -- active/disputed/revoked
)

decisions_audit (
  id UUID PRIMARY KEY,
  registration_id UUID,
  action TEXT,                                  -- ALLOW/WARN/BLOCK
  confidence FLOAT,
  similarity_scores JSONB,
  platform_policy_version INTEGER,
  timestamp TIMESTAMPTZ,
  ip_hash TEXT                                  -- anonymized
)
```

### Robust Fingerprinting (Multi-Layer Consensus)

```python
def generate_fingerprint(image_bytes: bytes) -> dict:
    return {
        'sha256': hashlib.sha256(image_bytes).hexdigest(),
        'phash': str(imagehash.phash(Image.open(BytesIO(image_bytes)))),
        'dhash': str(imagehash.dhash(Image.open(BytesIO(image_bytes)))),
        'dct_hash': compute_dct_hash(image_bytes),
        'sift_hash': compute_sift_hash(image_bytes),
        'clip_embedding': semantic_model.encode(image_bytes).tolist()
    }

def compute_similarity(fp_new: dict, fp_stored: dict) -> dict:
    scores = {
        'exact': fp_new['sha256'] == fp_stored['sha256'],
        'perceptual': average([phash_sim, dhash_sim, ...]),
        'structural': average([dct_sim, sift_sim]),
        'semantic': cosine_similarity(fp_new['clip_embedding'], fp_stored['clip_embedding'])
    }
    return {
        'overall': sum(scores.values()) / len(scores),
        'requires_consensus': scores['exact'] or (scores['perceptual'] > 0.95 and scores['semantic'] > 0.90)
    }
```

- **Consensus Rule**: Block only if ≥3 layers agree above threshold  
- **Adversarial Hardening**: Periodic re-training of CLIP on evasion attempts (internal dataset)

## Security Implementation Highlights

- **Authentication**: Mutual TLS between platforms + scoped API keys (least privilege)  
- **Rate Limiting**: Redis-based token bucket per platform/IP  
- **Input Validation**: Strict Pydantic models, max thumbnail size 10MB, allowlisted MIME types  
- **Data Protection**: Thumbnails stored encrypted at rest, access via time-limited signed URLs  
- **Secrets Management**: Environment variables + HashiCorp Vault integration  
- **Observability**: Structured JSON logging, decision metrics exported to Prometheus  

## Deployment & Scaling

- **Horizontal Scaling**: Stateless validation workers behind load balancer  
- **Cold Path**: Registration/appeals via Celery workers  
- **Fail-Safe**: On internal error → default to ALLOW (platforms prefer minimal friction)  

This infrastructure turns CreativeGuard v2.1 into deployable, production-grade reality: secure, performant, maintainable, and politically viable for platform partnerships. It protects thumbnail ownership at upload time while respecting creator flexibility and platform control.  

Ready for implementation phases (MVP endpoints → vector integration → appeals dashboard). Let me know which component to code first.
