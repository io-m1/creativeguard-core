# Kubernetes Deployment

This directory contains Kubernetes manifests and Helm charts for deploying CreativeGuard Core in production.

## Prerequisites

- Kubernetes 1.24+ cluster
- Helm 3.10+
- kubectl configured to access your cluster
- Container image pushed to registry (ghcr.io or Docker Hub)

## Quick Deploy

### Using Helm (Recommended)

```bash
# Add repository (when available)
helm repo add creativeguard https://charts.creativeauthority.com
helm repo update

# Install release
helm install creativeguard creativeguard/creativeguard \
  --namespace creativeguard \
  --create-namespace \
  --values values-prod.yaml

# Verify installation
helm status creativeguard -n creativeguard
kubectl get pods -n creativeguard
```

### Manual Deployment

```bash
# Apply manifests
kubectl apply -f k8s/creativeguard/templates/

# Check rollout
kubectl rollout status deployment/creativeguard-api -n creativeguard
```

## Configuration

### Key Configuration Files

- **`Chart.yaml`** - Helm chart metadata
- **`values-prod.yaml`** - Production configuration values
- **`templates/`** - Kubernetes manifests (deployment, service, ingress, etc.)

### Common Values

```yaml
# Number of API replicas
replicaCount: 3

# Container image
image:
  repository: ghcr.io/io-m1/creativeguard-core
  tag: "v0.1.0"
  pullPolicy: IfNotPresent

# Service configuration
service:
  type: ClusterIP
  port: 8000

# Ingress for external access
ingress:
  enabled: true
  className: nginx
  hosts:
    - host: api.creativeguard.io
      paths:
        - path: /
          pathType: Prefix

# Database settings
postgresql:
  enabled: true
  auth:
    database: creativeguard
    username: creativeguard
    password: secure-password  # Use secrets in production!

# Redis caching
redis:
  enabled: true
  auth:
    enabled: false

# Resource limits
resources:
  limits:
    cpu: 1000m
    memory: 1Gi
  requests:
    cpu: 500m
    memory: 512Mi

# Autoscaling
autoscaling:
  enabled: true
  minReplicas: 3
  maxReplicas: 10
  targetCPUUtilizationPercentage: 70
```

### Secrets Management

Use Kubernetes Secrets for sensitive data:

```bash
# Create secret from .env file
kubectl create secret generic creativeguard-secrets \
  --from-env-file=.env.prod \
  -n creativeguard

# Reference in values.yaml
envFrom:
  - secretRef:
      name: creativeguard-secrets
```

Or use external secret management (Sealed Secrets, External Secrets Operator, etc.)

## Monitoring

### Prometheus Metrics

Metrics are exposed at `http://[pod]:8000/metrics`

### Logging

View pod logs:
```bash
# Current pod logs
kubectl logs -n creativeguard deployment/creativeguard-api

# Tail logs
kubectl logs -n creativeguard deployment/creativeguard-api -f

# Previous pod (if crashed)
kubectl logs -n creativeguard deployment/creativeguard-api --previous
```

### Health Checks

Health check endpoint: `http://[pod]:8000/health`

```bash
# Test from within cluster
kubectl exec -n creativeguard deployment/creativeguard-api -- \
  curl http://localhost:8000/health
```

## Upgrade

```bash
# Upgrade Helm release
helm upgrade creativeguard ./creativeguard \
  --namespace creativeguard \
  --values values-prod.yaml

# Rollback if needed
helm rollback creativeguard -n creativeguard
```

## Troubleshooting

### Check pod status
```bash
kubectl describe pod -n creativeguard <pod-name>
```

### Check events
```bash
kubectl get events -n creativeguard --sort-by='.lastTimestamp'
```

### Port forward for debugging
```bash
kubectl port-forward -n creativeguard pod/creativeguard-api-xxx 8000:8000
```

### Check persistent volumes
```bash
kubectl get pv,pvc -n creativeguard
```

## Production Checklist

- [ ] Configure SSL/TLS certificates
- [ ] Set up proper secret management
- [ ] Configure database backups
- [ ] Setup monitoring and alerting
- [ ] Configure network policies
- [ ] Enable resource quotas
- [ ] Setup ingress with proper DNS
- [ ] Configure pod disruption budgets
- [ ] Test failover and recovery
- [ ] Document runbooks

## Resources

- [Kubernetes Documentation](https://kubernetes.io/docs/)
- [Helm Documentation](https://helm.sh/docs/)
- [CreativeGuard API Documentation](../deployment/PRODUCTION_DEPLOYMENT.md)

---

For support: support@creativeauthority.com
