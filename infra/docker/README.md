# Docker — Analytics Platform

This folder contains Docker configurations for containerizing the Analytics Platform.

## Files

- `api.Dockerfile` — Multi-stage Dockerfile for FastAPI backend
- `app.Dockerfile` — Multi-stage Dockerfile for Next.js frontend
- `docker-compose.yml` — Local development compose file
- `nginx.conf` — Nginx reverse proxy configuration

## Quick Start

### Build Images

```bash
# From repository root
docker build -f infra/docker/api.Dockerfile -t analytics-api:latest .
docker build -f infra/docker/app.Dockerfile -t analytics-dashboard:latest .
```

### Run with Docker Compose

```bash
cd infra/docker
docker-compose up --build
```

Services will be available at:
- API: http://localhost:8000
- Dashboard: http://localhost:3000
- API Docs: http://localhost:8000/docs

## Dockerfile Details

### API (FastAPI)

**Multi-stage build:**
1. **Builder stage**: Installs Python dependencies
2. **Production stage**: Minimal runtime image with non-root user

**Features:**
- Non-root user (`appuser`) for security
- Health check via `/health` endpoint
- `PYTHONUNBUFFERED=1` for proper logging
- Sample data copied for local development

**Build args:**
- None required (configuration via environment variables)

**Environment variables:**
- `ENVIRONMENT` — `dev`, `staging`, `prod`
- `LOG_LEVEL` — `DEBUG`, `INFO`, `WARNING`, `ERROR`
- `CORS_ORIGINS` — Comma-separated allowed origins

### App (Next.js)

**Multi-stage build:**
1. **Deps stage**: Installs npm dependencies
2. **Builder stage**: Builds Next.js application
3. **Runner stage**: Production runtime with non-root user

**Features:**
- Non-root user (`nextjs`) for security
- Health check on port 3000
- Minimal production image
- Option for static export with nginx (commented)

**Build args:**
- `NEXT_PUBLIC_ANALYTICS_API_URL` — API URL for build-time injection

**Environment variables:**
- `NODE_ENV` — Always `production` in container
- `NEXT_PUBLIC_ANALYTICS_API_URL` — Runtime API URL
- `NEXT_PUBLIC_ANALYTICS_API_KEY` — API key for authentication

## Production Recommendations

1. **Image scanning**: Run Trivy or similar before deployment
2. **Multi-arch builds**: Use `docker buildx` for ARM64/AMD64
3. **Layer caching**: Use CI cache to speed up builds
4. **Size optimization**: Current images are ~200-300MB; consider distroless for smaller size

## Example: CI/CD Build

```yaml
# GitHub Actions example
- name: Build and push API
  uses: docker/build-push-action@v5
  with:
    context: .
    file: infra/docker/api.Dockerfile
    push: true
    tags: your-registry/analytics-api:${{ github.sha }}
    cache-from: type=gha
    cache-to: type=gha,mode=max
```
