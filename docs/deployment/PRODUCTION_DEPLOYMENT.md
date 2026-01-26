"""
CreativeGuard Core - Production Deployment Guide
Complete infrastructure setup, configuration, and operational procedures.
"""

# ============================================================================
# DEPLOYMENT ARCHITECTURE
# ============================================================================

## Production Stack

- **API Layer**: FastAPI 0.109 on Uvicorn (8+ workers)
- **Database**: PostgreSQL 14+ (HA with streaming replication)
- **Cache**: Redis 7+ Cluster (3+ nodes)
- **Message Queue**: Celery with RabbitMQ or Redis backend
- **Vector DB**: Pinecone (production) or self-hosted Weaviate
- **Storage**: AWS S3 for fingerprints/evidence
- **Monitoring**: Prometheus + Grafana
- **Logging**: ELK Stack (Elasticsearch, Logstash, Kibana)
- **Tracing**: Jaeger or Tempo
- **Container Orchestration**: Kubernetes 1.27+

## Geographic Distribution

```
┌─────────────────────────────────────────────┐
│         Global Load Balancer (AWS ALB)       │
└─────────────────────────────────────────────┘
           ↓                    ↓
    ┌──────────────┐    ┌──────────────┐
    │ US-East-1   │    │ EU-West-1   │
    │ (Primary)   │    │ (Standby)    │
    ├──────────────┤    ├──────────────┤
    │ K8s Cluster │    │ K8s Cluster  │
    │ 10+ Nodes   │    │ 5+ Nodes     │
    │ PostgreSQL  │    │ PostgreSQL   │
    │ Redis Cache │    │ Redis Cache  │
    └──────────────┘    └──────────────┘
           ↓                    ↓
    ┌──────────────────────────────────────────┐
    │    Pinecone Vector DB (Multi-region)     │
    │  Replicated: US, EU, APAC                │
    └──────────────────────────────────────────┘
```

# ============================================================================
# KUBERNETES DEPLOYMENT
# ============================================================================

## Namespace Strategy

```yaml
# namespaces
- production:      Live traffic, HA, auto-scaling
- staging:         Pre-prod validation, canary deployments
- monitoring:      Prometheus, Grafana, AlertManager
- logging:         ELK Stack
- system:          Ingress, kube-system components
```

## Pod Specifications

```yaml
# Creative Guard API Deployment
apiVersion: apps/v1
kind: Deployment
metadata:
  name: creativeguard-api
  namespace: production
spec:
  replicas: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: creativeguard-api
  template:
    metadata:
      labels:
        app: creativeguard-api
        version: v1
    spec:
      # Pod disruption budget
      topologySpreadConstraints:
      - maxSkew: 1
        topologyKey: kubernetes.io/hostname
        whenUnsatisfiable: DoNotSchedule
      
      containers:
      - name: api
        image: creativeguard:latest
        imagePullPolicy: IfNotPresent
        ports:
        - containerPort: 8000
          name: http
        - containerPort: 9090
          name: metrics
        
        env:
        - name: ENVIRONMENT
          value: "production"
        - name: DATABASE_URL
          valueFrom:
            secretKeyRef:
              name: creativeguard-secrets
              key: database-url
        - name: REDIS_URL
          valueFrom:
            secretKeyRef:
              name: creativeguard-secrets
              key: redis-url
        
        resources:
          requests:
            cpu: 1000m
            memory: 2Gi
          limits:
            cpu: 2000m
            memory: 4Gi
        
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 5
          failureThreshold: 3
        
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
          timeoutSeconds: 3
          failureThreshold: 2
        
        securityContext:
          runAsNonRoot: true
          runAsUser: 1000
          readOnlyRootFilesystem: true
          capabilities:
            drop:
            - ALL
      
      # PDB: Ensure minimum 8 pods running
      podDisruptionBudget:
        minAvailable: 8

# Horizontal Pod Autoscaling
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: creativeguard-hpa
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: creativeguard-api
  minReplicas: 10
  maxReplicas: 50
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
  - type: Pods
    pods:
      metric:
        name: creativeguard_validation_latency_seconds
      target:
        type: AverageValue
        averageValue: "500m"
```

# ============================================================================
# DATABASE CONFIGURATION
# ============================================================================

## PostgreSQL Production Setup

```sql
-- Connection pooling (PgBouncer)
[creativeguard]
host = db.prod.internal
port = 5432
dbname = creativeguard_prod
pool_mode = transaction
pool_size = 25
min_pool_size = 5
reserve_pool_size = 5
reserve_pool_timeout = 3

-- High Availability
-- Primary: db-primary.us-east-1.rds.amazonaws.com
-- Standby: db-standby.eu-west-1.rds.amazonaws.com
-- Read Replicas: db-read-*.region.rds.amazonaws.com (3 regions)

-- Replication configuration
max_wal_senders = 10
wal_level = replica
hot_standby = on
hot_standby_feedback = on

-- Performance tuning
shared_buffers = 32GB
effective_cache_size = 96GB
maintenance_work_mem = 2GB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
max_worker_processes = 8
max_parallel_workers_per_gather = 4
max_parallel_workers = 8
max_parallel_maintenance_workers = 4
```

## Table Optimization

```sql
-- Critical indexes for performance
CREATE INDEX CONCURRENTLY idx_registrations_sha256 
  ON registrations(sha256) 
  WHERE status = 'active';

CREATE INDEX CONCURRENTLY idx_registrations_platform_creator 
  ON registrations(platform_id, creator_id);

CREATE INDEX CONCURRENTLY idx_decisions_created_at 
  ON decisions_audit(created_at DESC);

CREATE INDEX CONCURRENTLY idx_decisions_platform_decision 
  ON decisions_audit(platform_id, decision)
  WHERE decision != 'ALLOW';

-- Partitioning for large tables
CREATE TABLE registrations_2024_q1 PARTITION OF registrations
  FOR VALUES FROM ('2024-01-01') TO ('2024-04-01');

-- Archiving old data
SELECT pg_size_pretty(pg_total_relation_size('registrations'));
```

# ============================================================================
# REDIS CLUSTER CONFIGURATION
# ============================================================================

## Redis Configuration

```
# redis.conf (Production)
bind 0.0.0.0
port 6379
protected-mode yes
daemonize no

# Memory
maxmemory 64gb
maxmemory-policy allkeys-lru

# Persistence
save 900 1
save 300 10
save 60 10000
appendonly yes
appendfsync everysec

# Replication
slave-read-only yes
slave-serve-stale-data yes
repl-diskless-sync yes
repl-diskless-sync-delay 5

# Cluster (if using Redis Cluster)
cluster-enabled yes
cluster-node-timeout 15000
cluster-replica-validity-factor 10
```

## Redis Cluster Setup

```bash
# 6 nodes: 3 primary, 3 replica
redis-cli --cluster create \
  redis-1.prod:6379 redis-2.prod:6379 redis-3.prod:6379 \
  redis-4.prod:6379 redis-5.prod:6379 redis-6.prod:6379 \
  --cluster-replicas 1

# Verify cluster
redis-cli -c cluster nodes
redis-cli -c cluster info
```

# ============================================================================
# SECURITY & COMPLIANCE
# ============================================================================

## TLS/mTLS Configuration

```yaml
# istio VirtualService for mTLS
apiVersion: networking.istio.io/v1alpha3
kind: VirtualService
metadata:
  name: creativeguard-vs
spec:
  hosts:
  - creativeguard-api
  http:
  - match:
    - uri:
        prefix: "/api/v1"
    route:
    - destination:
        host: creativeguard-api
        port:
          number: 8000
    timeout: 30s
    retries:
      attempts: 3
      perAttemptTimeout: 10s

---
# PeerAuthentication for mTLS
apiVersion: security.istio.io/v1beta1
kind: PeerAuthentication
metadata:
  name: default
spec:
  mtls:
    mode: STRICT  # Enforce mTLS
```

## Data Encryption

```
# At-rest encryption
- PostgreSQL: TDE (Transparent Data Encryption)
- Redis: Redis Enterprise encryption module
- S3: AES-256 with KMS key rotation

# In-transit encryption
- TLS 1.3 for all external connections
- mTLS for internal service-to-service
- VPN for database access
```

## API Key Management

```python
# Rotation strategy
- Key lifetime: 90 days maximum
- Automatic alerts at 75 days
- Grace period: 7 days overlapping keys
- Audit trail: All key operations logged

# Key formats
- Format: {prefix}-{random-32-bytes-base64}
- Prefix: platform ID (e.g., "platform-xyz-")
- Storage: Hashed in database (SHA-256), salted

# Revocation
- Immediate revocation for suspected compromise
- 24-hour revocation for normal rotation
- All validations reject revoked keys
```

# ============================================================================
# MONITORING & ALERTING
# ============================================================================

## Prometheus Scrape Configuration

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s
  external_labels:
    environment: production
    region: us-east-1

scrape_configs:
- job_name: 'creativeguard-api'
  static_configs:
  - targets: ['localhost:9090']
  relabel_configs:
  - source_labels: [__meta_kubernetes_pod_name]
    action: replace
    target_label: pod

- job_name: 'creativeguard-workers'
  static_configs:
  - targets: ['localhost:9091']

- job_name: 'postgres'
  static_configs:
  - targets: ['db-exporter:9187']

- job_name: 'redis'
  static_configs:
  - targets: ['redis-exporter:9121']
```

## Alert Rules

```yaml
groups:
- name: creativeguard-alerts
  rules:
  
  # High latency alert
  - alert: HighValidationLatency
    expr: histogram_quantile(0.99, creativeguard_validation_latency_seconds) > 1.0
    for: 5m
    annotations:
      severity: warning
      summary: "Validation latency > 1s (p99)"
  
  # Low cache hit rate
  - alert: LowCacheHitRate
    expr: creativeguard_cache_hit_ratio < 0.70
    for: 10m
    annotations:
      severity: warning
      summary: "Cache hit rate < 70%"
  
  # Database connection pool exhausted
  - alert: DBConnectionPoolExhausted
    expr: database_connection_pool_usage > 0.95
    for: 2m
    annotations:
      severity: critical
      summary: "Database connection pool near exhaustion"
  
  # Rate limit violations spike
  - alert: RateLimitSpiking
    expr: rate(creativeguard_rate_limit_hits_total[5m]) > 100
    for: 1m
    annotations:
      severity: warning
      summary: "Rate limit violations spiking"
```

# ============================================================================
# BACKUP & DISASTER RECOVERY
# ============================================================================

## Backup Strategy

```bash
# Database backups
- Full backup: Daily at 02:00 UTC
- Incremental: Every 6 hours
- WAL archival: Continuous to S3
- Retention: 30 days for full, 90 days for WAL
- RPO: < 1 hour
- RTO: < 15 minutes

# Vector DB backups
- Pinecone: Built-in replication (RPO: minutes)
- Daily snapshot export to S3
- Point-in-time recovery: 7 days

# S3 Versioning
- All buckets: Versioning enabled
- MFA delete: Enabled for critical buckets
- Lifecycle: Archive to Glacier after 90 days
```

## Disaster Recovery Plan

```
Scenario 1: Regional failure (US-East-1)
- RTO: 2 minutes (automatic failover)
- Active-active: Switch to EU-West-1
- Data sync: < 1 second lag (RDS replication)

Scenario 2: Data corruption
- RTO: 1 hour (restore from backup)
- Snapshots: Hourly to S3
- PITR: Available for 35 days

Scenario 3: Complete failure
- RTO: 4 hours (full infrastructure rebuild)
- Infrastructure as Code: Terraform/CloudFormation
- Deployment automation: Jenkins/GitLab CI/CD
```

# ============================================================================
# PERFORMANCE OPTIMIZATION
# ============================================================================

## Caching Strategy

```
Layer 1: Application Cache (Redis)
- TTL: 1 hour
- Key: sha256(thumbnail_bytes)
- Values: Full validation response
- Hit rate target: > 75%

Layer 2: CDN Cache (CloudFront)
- Immutable responses: 30 days
- Mutable responses: 5 minutes
- Cache key: SHA256 + platform_id

Layer 3: Database Query Cache
- Registration lookups: 5 minutes
- Policy lookups: 1 hour (invalidate on update)
```

## Query Optimization

```sql
-- Validate indices are used
EXPLAIN ANALYZE
SELECT r.* FROM registrations r
WHERE r.platform_id = 'platform-123'
AND r.sha256 = 'abc123...';

-- Expected: Index Scan on idx_registrations_platform_sha256

-- Monitor slow queries
SELECT query, mean_exec_time, calls
FROM pg_stat_statements
WHERE mean_exec_time > 100
ORDER BY mean_exec_time DESC;
```

# ============================================================================
# OPERATIONAL PROCEDURES
# ============================================================================

## Deployment Checklist

```
Pre-deployment
☐ Code review and approval
☐ All tests passing (unit, integration, e2e)
☐ Load testing: < 500ms p99 latency
☐ Security scan: SAST/DAST clean
☐ Dependency audit: No vulnerabilities
☐ Database migration tested
☐ Rollback plan documented

During deployment
☐ Blue-green deployment active
☐ Health checks passing
☐ Metrics normal (no spikes)
☐ Error rate < 0.1%
☐ Latency unchanged or improved

Post-deployment
☐ Smoke tests passing
☐ User feedback monitored
☐ Error rate stable
☐ Performance validated
☐ Documentation updated
```

## Scaling Operations

```
Horizontal Scaling
- Trigger: CPU > 70% OR Memory > 80% for 5 min
- Scale up: +2 pods immediately
- Scale down: -1 pod every 10 minutes (if < 50% utilization)
- Max pods: 50 per region
- Grace period: 5 minutes minimum

Vertical Scaling (DB)
- Trigger: Connection pool > 90%
- Action: Upgrade to next tier
- Maintenance window: Off-peak hours
- Zero-downtime: Read replicas promoted if needed
```

# ============================================================================
# COST OPTIMIZATION
# ============================================================================

## Resource Allocation

```
Pod Resources
- Request: 1 CPU, 2 GB RAM
- Limit: 2 CPU, 4 GB RAM
- Target utilization: 70% average
- Estimated: $2,500/month for 10+ sustained pods

Database
- t3.2xlarge PostgreSQL: $3,200/month
- 1TB SSD storage: $120/month
- Automated backups: Included
- Multi-AZ: +30% cost (~$960/month)

Cache
- Redis r6g.xlarge cluster (3 nodes): $1,200/month
- Network: $100/month

Vector DB (Pinecone)
- p1 index, 500M vectors: $2,000/month
- Query budget: $500/month

Estimated monthly cost: $8,000-10,000 USD
```

# ============================================================================
# INCIDENT RESPONSE
# ============================================================================

## On-Call Runbook

```
1. Detection
   - Alert fires → Page on-call engineer
   - Severity levels: Critical, High, Medium, Low
   - Critical: Immediate acknowledgement required

2. Initial Response (< 5 minutes)
   - Acknowledge alert
   - Check service status dashboard
   - Review recent deployments
   - Check for database/infrastructure issues

3. Investigation (< 15 minutes)
   - Review error logs in ELK
   - Check metrics in Prometheus/Grafana
   - Query distributed traces (Jaeger)
   - Identify root cause

4. Mitigation (< 30 minutes)
   - If deploy issue: Rollback previous version
   - If resource issue: Scale up / increase capacity
   - If data issue: Quarantine affected records
   - If security issue: Revoke compromised keys

5. Resolution
   - Restore to normal state
   - Post-incident review (24 hours)
   - Document learning
   - Update runbooks
```

---

**Next**: See [MONITORING.md] for detailed metrics and dashboards.
**Related**: [ARCHITECTURE.md], [SECURITY.md]
