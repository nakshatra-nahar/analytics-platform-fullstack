# Helm Charts — Analytics Platform

This folder contains Helm charts for deploying the Analytics Platform to Kubernetes.

## Chart Structure

```
analytics-platform/
├── Chart.yaml           # Chart metadata
├── values.yaml          # Default configuration values
└── templates/
    ├── _helpers.tpl     # Template helpers
    ├── api-deployment.yaml
    ├── api-service.yaml
    ├── app-deployment.yaml
    ├── app-service.yaml
    ├── ingress.yaml
    ├── hpa.yaml         # Horizontal Pod Autoscaler
    └── pdb.yaml         # Pod Disruption Budget
```

## Features

- **Multi-component deployment**: API (FastAPI) + App (Next.js)
- **Security hardened**: Non-root users, read-only filesystems, dropped capabilities
- **Production ready**: Health checks, resource limits, PDB, HPA
- **Configurable**: Environment-specific values via overrides

## Usage

### Install

```bash
# From infra/helm directory
helm upgrade --install analytics ./analytics-platform \
  --namespace analytics \
  --create-namespace \
  --set api.image.repository=your-registry/analytics-api \
  --set api.image.tag=v1.0.0 \
  --set app.image.repository=your-registry/analytics-dashboard \
  --set app.image.tag=v1.0.0
```

### Preview Templates

```bash
helm template analytics ./analytics-platform
```

### Validate Chart

```bash
helm lint ./analytics-platform
```

### Environment-Specific Deployments

Create environment-specific values files:

```bash
# Production
helm upgrade --install analytics ./analytics-platform \
  -f values-prod.yaml \
  --namespace analytics-prod

# Staging
helm upgrade --install analytics ./analytics-platform \
  -f values-staging.yaml \
  --namespace analytics-staging
```

## Configuration

Key values to override for production:

| Parameter | Description | Default |
|-----------|-------------|---------|
| `global.environment` | Environment name | `dev` |
| `api.replicaCount` | API replicas | `2` |
| `api.image.repository` | API image registry | `your-registry/analytics-api` |
| `api.autoscaling.enabled` | Enable HPA | `false` |
| `ingress.hosts[0].host` | Ingress hostname | `analytics.example.com` |
| `secrets.existingSecret` | External secret name | `""` |

## Example: Production Values

```yaml
# values-prod.yaml
global:
  environment: prod

api:
  replicaCount: 3
  autoscaling:
    enabled: true
    minReplicas: 3
    maxReplicas: 20
  resources:
    requests:
      cpu: 250m
      memory: 512Mi
    limits:
      cpu: 1000m
      memory: 1Gi

app:
  replicaCount: 3

ingress:
  hosts:
    - host: analytics.yourcompany.com
      paths:
        - path: /api
          pathType: Prefix
          service: api
        - path: /
          pathType: Prefix
          service: app
  tls:
    - secretName: analytics-tls
      hosts:
        - analytics.yourcompany.com

secrets:
  existingSecret: analytics-secrets
```
