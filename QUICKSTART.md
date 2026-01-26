# CreativeGuard Quick Reference

## 30-Second Startup

```bash
# Terminal 1: Start Docker stack
docker-compose up

# Terminal 2: Check API is running
curl http://localhost:8000/health

# Terminal 3: View OpenAPI docs
open http://localhost:8000/docs
```

## Common Tasks

### Test Validation Endpoint
```bash
curl -X POST http://localhost:8000/api/v1/validate \
  -H "X-Platform: youtube" \
  -H "X-API-Key: dev-key-change-in-prod" \
  -H "Content-Type: application/json" \
  -d '{
    "thumbnail_bytes": "iVBORw0KGgoAAAANS...",
    "mime_type": "image/jpeg",
    "size_bytes": 45123,
    "platform": "youtube",
    "uploader_platform_id": "UC_test",
    "video_id": "vid_001"
  }'
```

### Register New Content
```bash
curl -X POST http://localhost:8000/api/v1/register \
  -H "X-Platform: youtube" \
  -H "X-API-Key: dev-key-change-in-prod" \
  -H "Content-Type: application/json" \
  -d '{
    "thumbnail_bytes": "iVBORw0KGgoAAAANS...",
    "mime_type": "image/jpeg",
    "size_bytes": 45123,
    "platform": "youtube",
    "uploader_platform_id": "UC_test",
    "video_id": "vid_001",
    "license_type": "single-use",
    "title": "My Content"
  }'
```

### Check Database
```bash
# Connect to PostgreSQL
docker-compose exec postgres psql -U creativeguard -d creativeguard_db

# List all registrations
SELECT id, fingerprint_sha256, platform, status FROM registrations;

# View recent decisions
SELECT action, confidence, timestamp FROM decisions_audit ORDER BY timestamp DESC LIMIT 10;
```

### View Logs
```bash
# API logs
docker-compose logs -f api

# Worker logs
docker-compose logs -f worker

# All logs
docker-compose logs -f
```

### Check Cache
```bash
# Connect to Redis
docker-compose exec redis redis-cli

# View cached validations
KEYS validation:*

# Get specific cached result
GET validation:<sha256-hash>

# Clear all cache
FLUSHALL
```

## Key Configuration Variables

| Variable | Purpose | Default |
|----------|---------|---------|
| `DB_HOST` | PostgreSQL host | localhost |
| `DB_PASSWORD` | Database password | changeme |
| `REDIS_HOST` | Redis host | localhost |
| `SECURITY_RATE_LIMIT_REQUESTS_PER_MINUTE` | Rate limit threshold | 1000 |
| `FINGERPRINTING_PHASH_THRESHOLD` | Perceptual hash similarity threshold | 0.95 |
| `FINGERPRINTING_SEMANTIC_THRESHOLD` | CLIP embedding similarity threshold | 0.90 |
| `VALIDATION_MAX_THUMBNAIL_SIZE_BYTES` | Max thumbnail size | 10485760 (10MB) |

See `.env.example` for complete list.

## API Response Codes

| Status | Meaning |
|--------|---------|
| 200 | Validation successful |
| 201 | Registration successful |
| 400 | Bad request (invalid input) |
| 401 | Unauthorized (missing/invalid API key) |
| 409 | Conflict (duplicate registration) |
| 429 | Rate limited |
| 500 | Server error |

## Fingerprinting Explanation

**Multi-layer detection:**
1. **SHA256**: Exact binary match (instant, 100% accurate)
2. **pHash/dHash**: Perceptual - detects minor edits (crops, resizes)
3. **DCT**: Structural - detects color/brightness changes
4. **CLIP**: Semantic - ML-based content understanding

**Decision Rule:**
```
BLOCK if:
  - SHA256 exact match, OR
  - (pHash similarity > 0.95 AND CLIP similarity > 0.90)

WARN if: Overall similarity > 0.85

ALLOW if: No match or similarity < 0.70
```

## File Locations

| What | Where |
|------|-------|
| API endpoints | `app/api/v1/endpoints.py` |
| Fingerprinting logic | `app/services/fingerprinting.py` |
| Validation engine | `app/services/validation.py` |
| Database models | `app/core/models.py` |
| Configuration | `app/core/config.py` |
| Request/response schemas | `app/schemas/validation.py` |
| Background tasks | `app/tasks/celery.py` |

## Debugging

### Verbose Logging
```bash
# Set in .env
OBSERVABILITY_LOG_LEVEL=DEBUG
OBSERVABILITY_LOG_FORMAT=json  # or 'text'
```

### Database Query Logging
```sql
-- In PostgreSQL
SET log_min_duration_statement = 100;  -- Log queries > 100ms
SELECT query, mean_exec_time FROM pg_stat_statements ORDER BY mean_exec_time DESC;
```

### Profile API Requests
```bash
# Add to .env
OBSERVABILITY_LOG_REQUESTS=true
OBSERVABILITY_LOG_RESPONSES=true

# View detailed request/response in logs
docker-compose logs -f api | grep "request_id"
```

## Performance Optimization

### Current Bottlenecks
1. **Similarity search**: O(n) with 100 registrations scanned sequentially
   - *Solution Phase 2*: Pinecone vector DB for O(log n) search

2. **CLIP embeddings**: Lazy-loaded on first use (expensive)
   - *Solution*: Pre-load model in initialization or use cheaper models

3. **Database queries**: No query caching beyond Redis
   - *Solution*: PostgreSQL query result caching or materialized views

### Monitoring Performance
```bash
# View Prometheus metrics
curl http://localhost:8001/metrics

# Key metrics
curl http://localhost:8001/metrics | grep validation_latency
curl http://localhost:8001/metrics | grep cache_hit_rate
```

## Common Issues

### 502 Bad Gateway from Docker Compose
```bash
# Check API is running
docker-compose logs api

# Verify database is ready
docker-compose logs postgres | grep "database system is ready"

# Restart services
docker-compose restart api
```

### Rate Limited in Testing
```bash
# Increase rate limit in .env
SECURITY_RATE_LIMIT_REQUESTS_PER_MINUTE=10000

# Or use different IPs
curl --header "X-Forwarded-For: 127.0.0.1" ...
curl --header "X-Forwarded-For: 127.0.0.2" ...
```

### Cache Not Working
```bash
# Check Redis connection
docker-compose exec redis redis-cli ping

# Clear cache and retry
docker-compose exec redis redis-cli FLUSHALL

# Check Redis logs
docker-compose logs redis
```

## Testing Checklist

- [ ] API starts without errors (`docker-compose up`)
- [ ] Health check passes (`curl http://localhost:8000/health`)
- [ ] Can register content (201 response, registration_id returned)
- [ ] Can validate content (returns action + confidence)
- [ ] Rate limiting works (429 after 1000 requests/min)
- [ ] Database has audit logs (`SELECT * FROM decisions_audit`)
- [ ] Cache is being used (Redis has `validation:*` keys)
- [ ] Logs are structured JSON format
- [ ] Celery worker processes tasks
- [ ] OpenAPI docs load (`http://localhost:8000/docs`)

## Need More Help?

- **Architecture questions?** → See [BRAIN.md](BRAIN.md)
- **How to deploy?** → See [README.md](README.md)
- **Implementation details?** → See [IMPLEMENTATION.md](IMPLEMENTATION.md)
- **API documentation?** → Visit `/docs` endpoint in running API
- **Code questions?** → Check docstrings in source files

---

**Quick Links:**
- API Docs: http://localhost:8000/docs
- Health Check: http://localhost:8000/health
- Metrics: http://localhost:8001/metrics
- Configuration: .env.example
