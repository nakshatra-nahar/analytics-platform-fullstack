# Analytics Platform — Fullstack Engineer Assessment

This repository contains my solution for the Black Dog Labs Fullstack Engineer assessment.

## Quick Start

### Prerequisites
- Python 3.11+ (with `uv` package manager)
- Node.js 18+ (with npm)
- Git

### 1) Install Dependencies

```bash
# API (Python/FastAPI)
cd src/api
uv venv
source .venv/bin/activate  # or `.venv\Scripts\activate` on Windows
uv pip install -r requirements.txt

# SDK (TypeScript)
cd ../sdk
npm install

# App (Next.js)
cd ../app
npm install
```

### 2) Run the API

```bash
cd src/api
source .venv/bin/activate
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**API URLs:**
- Base URL: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health check: http://localhost:8000/health

**Sample requests:**

```bash
# Health check
curl http://localhost:8000/health

# Get events (requires auth header)
curl -H "Authorization: Bearer dev-token" \
     "http://localhost:8000/api/v1/events"

# Get metrics summary
curl -H "Authorization: Bearer dev-token" \
     "http://localhost:8000/api/v1/metrics/summary?start_date=2025-12-15&end_date=2025-12-20"

# Ingest events
curl -X POST http://localhost:8000/api/v1/events \
     -H "Authorization: Bearer dev-token" \
     -H "Content-Type: application/json" \
     -H "X-Idempotency-Key: unique-key-123" \
     -d '{"events": [{"event_type": "page_view", "user_id": "u001", "properties": {"path": "/test"}}]}'
```

### 3) Run the SDK Tests

```bash
cd src/sdk
npm test
```

Tests cover:
- Event batching and flush behavior
- Cursor-based pagination iteration
- Authorization header injection
- Error handling

### 4) Run the Next.js App

```bash
cd src/app
npm run dev
```

**App URL:** http://localhost:3000

The dashboard at `/dashboard` displays:
- Metrics summary cards (fetched from API)
- Events table with infinite scroll
- Filter dropdown for event types

**Note:** The API must be running for the app to load data.

### 5) Run API Tests

```bash
# From project root
cd src/api
source .venv/bin/activate
cd ../..
pytest tests/ -v
```

Tests cover:
- Health endpoint
- Auth middleware (401 for missing/invalid tokens)
- Idempotency (409 for duplicate keys)
- Cursor pagination structure
- Payload validation (422 for invalid data)
- OpenAPI docs availability

---

## Project Structure

```
├── src/
│   ├── api/                 # FastAPI backend
│   │   ├── main.py          # API endpoints and middleware
│   │   ├── schemas.py       # Pydantic models
│   │   └── requirements.txt # Python dependencies
│   ├── sdk/                 # TypeScript SDK
│   │   ├── src/
│   │   │   ├── client.ts    # AnalyticsClient class
│   │   │   ├── react.tsx    # React hooks and provider
│   │   │   └── types.ts     # Type definitions
│   │   └── package.json
│   └── app/                 # Next.js dashboard
│       ├── app/             # App router pages
│       └── components/      # React components
├── sql/
│   └── queries.sql          # SQL queries and DDL (T1)
├── infra/
│   ├── terraform/           # IaC for Azure/AWS
│   ├── docker/              # Dockerfiles (optional)
│   └── helm/                # Kubernetes charts (optional)
├── tests/
│   └── test_api.py          # API tests
├── sample_data/             # Sample CSV/NDJSON data
├── answers.md               # Written responses
├── WORKLOG.md               # Time tracking and AI usage
└── README.md                # This file
```

---

## Terraform / IaC

Both Azure and AWS configurations are provided in `infra/terraform/`.

### Azure (Preferred)

```bash
cd infra/terraform/azure
terraform init
terraform plan -var="environment=dev"
```

**Resources provisioned:**
- Container App Environment + Container App (API)
- Azure Key Vault (secrets)
- Cosmos DB (flexible schema for events)
- Log Analytics Workspace (monitoring)
- Managed Identity (least-privilege)

### AWS (Alternative)

```bash
cd infra/terraform/aws
terraform init
terraform plan -var="environment=dev"
```

**Resources provisioned:**
- ECS Cluster + Fargate Service
- Application Load Balancer
- Secrets Manager
- DynamoDB (events table with GSIs)
- CloudWatch Logs
- IAM roles (least-privilege)

### State Management

For production, configure remote state:
- **Azure:** Azure Storage Account backend
- **AWS:** S3 bucket + DynamoDB lock table

Use Terraform workspaces for environment separation:
```bash
terraform workspace new staging
terraform workspace select prod
```

---

## Docker & Kubernetes (Optional)

### Docker Build

```bash
# Build images from repo root
docker build -f infra/docker/api.Dockerfile -t analytics-api:latest .
docker build -f infra/docker/app.Dockerfile -t analytics-dashboard:latest .

# Run with docker-compose
cd infra/docker
docker-compose up --build
```

### Helm Deployment

```bash
cd infra/helm
helm upgrade --install analytics ./analytics-platform \
  --namespace analytics \
  --create-namespace \
  --set api.image.tag=latest \
  --set app.image.tag=latest
```

See `infra/docker/README.md` and `infra/helm/README.md` for detailed documentation.

---

## Key Design Decisions

### Cursor-based Pagination
- Cursor encodes `event_id` + `timestamp` as base64 JSON
- More efficient than offset-based for large datasets
- Stable pagination even with concurrent inserts

### Event Batching in SDK
- Events queued in memory, flushed every 5s or when batch reaches 10 events
- Idempotency key auto-generated per batch
- Graceful flush on client destruction

### Tenant Isolation
- `org_id` extracted from JWT token claims (never from user input)
- All queries filtered by `org_id` server-side
- Database indexes include `org_id` as prefix

### Schema Evolution
- `properties` stored as JSONB for flexibility
- `schema_version` field enables versioned validation
- API validates known event types; unknown types pass through

---

## Known Limitations & Future Work

### Current limitations:
- In-memory data store (no persistence between restarts)
- Mock JWT verification (no real signature validation)
- No real authentication flow (OAuth/OIDC)

### With more time:
- PostgreSQL/Cosmos DB integration with connection pooling
- Real JWT verification using python-jose
- Redis for idempotency key storage (with TTL)
- Background job for metrics pre-aggregation
- Rate limiting middleware
- Comprehensive integration tests with test database

---

## Environment Variables

### API
- `CORS_ORIGINS`: Comma-separated allowed origins (default: localhost:3000)
- `LOG_LEVEL`: Logging level (default: INFO)

### App (Next.js)
- `NEXT_PUBLIC_ANALYTICS_API_URL`: API base URL (default: http://localhost:8000)
- `NEXT_PUBLIC_ANALYTICS_API_KEY`: API key for authentication

---

_See `candidate_brief.md` for full assessment instructions._
