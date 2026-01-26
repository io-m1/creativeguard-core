# External Services & Platform Signups Required

## Critical (Required for Production)

### 1. **AWS Account & S3**
**Purpose:** Thumbnail storage, compliance audit trails, GDPR/CCPA evidence preservation

**What you need:**
- AWS account (free tier eligible for testing)
- S3 bucket named `creativeguard-thumbnails` (public)
- S3 bucket named `creativeguard-private` (private)
- IAM user with S3 access permissions

**Environment variables to set:**
```bash
S3_ACCESS_KEY_ID=<your-aws-access-key>
S3_SECRET_ACCESS_KEY=<your-aws-secret-key>
S3_REGION=us-east-1
S3_BUCKET_NAME=creativeguard-thumbnails
S3_BUCKET_PRIVATE=creativeguard-private
```

**Cost:** ~$0.023 per GB stored (very affordable for MVP)

**Setup time:** 15-20 minutes
- Create AWS account
- Create IAM user with S3 permissions
- Create two buckets
- Grab credentials

---

### 2. **PostgreSQL Database**
**Purpose:** Content registrations, validation decisions, appeals tracking, audit logs

**What you need:**
- PostgreSQL 13+ database
- Host, port, username, password, database name

**Options:**
- **Local:** Run via Docker Compose (included in project)
- **Managed:** AWS RDS, Heroku, Render, Railway
- **Free tier:** AWS RDS free for 12 months (if new account)

**Environment variables to set:**
```bash
DB_HOST=<your-postgres-host>
DB_PORT=5432
DB_USER=creativeguard
DB_PASSWORD=<strong-password>
DB_NAME=creativeguard_db
DB_POOL_SIZE=20
```

**Cost:** $0 (Docker) to ~$30/month (managed)

**Setup time:** 5 minutes (Docker) to 15 minutes (managed)

---

### 3. **Redis Cache**
**Purpose:** Rate limiting, validation result caching, session management, idempotency guards

**What you need:**
- Redis 6.0+ server
- Host, port, optional password

**Options:**
- **Local:** Run via Docker Compose (included in project)
- **Managed:** AWS ElastiCache, Upstash, Redis Cloud
- **Free tier:** Upstash offers free Redis tier

**Environment variables to set:**
```bash
REDIS_HOST=<your-redis-host>
REDIS_PORT=6379
REDIS_DB=0
REDIS_PASSWORD=<optional-password>  # Leave blank if no auth
```

**Cost:** $0 (Docker) to $0 (Upstash free tier)

**Setup time:** 3 minutes (Docker) to 10 minutes (managed)

---

## Optional but Recommended (Phase 2+)

### 4. **Pinecone (Vector Database)**
**Purpose:** Semantic similarity search at scale (500M+ registrations)

**When needed:** When you scale beyond linear search (Phase 2)

**What you need:**
- Pinecone account (free tier available)
- API key and environment

**Environment variables to set:**
```bash
VECTORDB_PROVIDER=pinecone
PINECONE_API_KEY=<your-api-key>
PINECONE_ENV=<your-environment>
VECTORDB_INDEX_NAME=creativeguard-registrations
```

**Cost:** $0-$100+/month depending on index size

**Setup time:** 10 minutes

**Note:** Currently falls back to in-memory search if not configured

---

### 5. **Weaviate (Alternative Vector DB)**
**Purpose:** Open-source alternative to Pinecone for semantic search

**When needed:** Phase 2+, only if you prefer open-source

**What you need:**
- Weaviate instance (can run self-hosted or managed)
- Host URL, optional API key

**Environment variables to set:**
```bash
VECTORDB_PROVIDER=weaviate
VECTORDB_URL=http://localhost:8080
VECTORDB_API_KEY=<optional-api-key>
```

**Cost:** $0 (self-hosted) to $100+/month (managed)

**Setup time:** 20-30 minutes (self-hosted)

---

### 6. **Sentry (Error Tracking - Recommended)**
**Purpose:** Error tracking, performance monitoring, issue alerts

**What you need:**
- Sentry account (free tier available)
- DSN (Data Source Name)

**Environment variables to set:**
```bash
OBSERVABILITY_SENTRY_DSN=<your-sentry-dsn>
OBSERVABILITY_SENTRY_ENVIRONMENT=production
OBSERVABILITY_SENTRY_TRACE_SAMPLE_RATE=0.1
```

**Cost:** Free tier covers small deployments

**Setup time:** 5 minutes

---

## Setup Checklist for Production

- [ ] **AWS Account + S3 Buckets**
  - [ ] Create AWS account
  - [ ] Create IAM user
  - [ ] Create 2 S3 buckets
  - [ ] Grab access key + secret key
  - [ ] Set `S3_*` environment variables

- [ ] **PostgreSQL Database**
  - [ ] Choose provider (Docker Compose vs managed)
  - [ ] Create database and user
  - [ ] Test connection
  - [ ] Set `DB_*` environment variables

- [ ] **Redis Cache**
  - [ ] Choose provider (Docker Compose vs managed)
  - [ ] Create Redis instance
  - [ ] Test connection
  - [ ] Set `REDIS_*` environment variables

- [ ] **Sentry (Optional but Recommended)**
  - [ ] Create Sentry account
  - [ ] Create project
  - [ ] Grab DSN
  - [ ] Set `OBSERVABILITY_SENTRY_*` environment variables

- [ ] **Test End-to-End**
  ```bash
  # Start backend with Docker Compose
  docker-compose up -d
  
  # Run health check
  curl http://localhost:8000/health
  
  # Run tests
  pytest tests/ -v
  ```

---

## Quick Start (Docker Compose)

The project includes `docker-compose.yml` that spins up PostgreSQL and Redis locally:

```bash
# Start all services
docker-compose up -d

# Check status
docker-compose ps

# Stop services
docker-compose down
```

**This handles:**
- PostgreSQL (port 5432)
- Redis (port 6379)
- Uvicorn API (port 8000)
- Celery worker + beat (background tasks)

**For S3, you still need AWS account** (can't run S3 locally easily, though LocalStack is an option)

---

## Environment Template

Create `.env` file based on `.env.example`:

```bash
# Core API
APP_NAME=CreativeGuard
APP_VERSION=0.1.0
ENVIRONMENT=production
DEBUG=false

# Database
DB_HOST=postgres
DB_PORT=5432
DB_USER=creativeguard
DB_PASSWORD=change-me-in-production
DB_NAME=creativeguard_db

# Cache
REDIS_HOST=redis
REDIS_PORT=6379

# AWS S3
S3_ACCESS_KEY_ID=your-key
S3_SECRET_ACCESS_KEY=your-secret
S3_REGION=us-east-1
S3_BUCKET_NAME=creativeguard-thumbnails

# Security
SECURITY_API_KEY_SECRET=your-random-secret-key
SECURITY_RATE_LIMIT_ENABLED=true

# Observability
OBSERVABILITY_SENTRY_DSN=optional-sentry-dsn
OBSERVABILITY_LOG_LEVEL=INFO
```

---

## Cost Summary (Monthly)

| Service | Dev | Production |
|---------|-----|------------|
| AWS S3 | $0 | $1-5 |
| PostgreSQL | $0 (Docker) | $30-100 (RDS) |
| Redis | $0 (Docker) | $0 (Upstash free) to $20+ |
| Sentry | Free | Free-$500+ |
| Pinecone (optional) | $0 | $0-100+ |
| **Total** | **$0** | **$31-600+** |

---

## No Additional Signups Required For

✅ **Included in this project:**
- FastAPI web framework
- SQLAlchemy ORM
- Celery task queue
- JWT authentication
- Rate limiting
- Multi-layer fingerprinting
- CLIP ML model
- Docker containerization
- Kubernetes manifests

✅ **Already in code:**
- Appeals workflow API
- Appeals database schema
- Storage service (S3-ready)
- Vector DB service (Pinecone/Weaviate ready)
- Monetization framework
- Observability setup

---

## Questions?

Refer to:
- [README.md](README.md) - Full user guide
- [QUICKSTART.md](QUICKSTART.md) - Development setup
- [docker-compose.yml](docker-compose.yml) - Local dev stack
