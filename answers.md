# answers.md — Written Responses

---

## A) API Design & Evolution

### How would you version your API?
**Choice: URL path versioning (`/api/v1/`, `/api/v2/`)**

**Pros:**
- Explicit and visible in every request — easy to debug and audit
- Clear separation of versions in routing/code organization
- Works with all clients (curl, browsers, SDKs) without special configuration
- Easy to deprecate: just stop routing to `/v1/` after migration window

**Cons:**
- URL pollution — each version is a different "resource"
- Can lead to code duplication if not carefully structured
- Breaking change to URL structure itself

**Alternatives considered:**
- **Header versioning** (`Accept: application/vnd.api+json; version=2`): Cleaner URLs but harder to test, requires client configuration, caching issues
- **Query param** (`?version=2`): Confusing semantics (version isn't a filter), caching complications

### Backward-compatible vs Breaking Changes Strategy

**Backward-compatible changes (no version bump):**
- Adding new optional fields to responses
- Adding new endpoints
- Adding new optional query parameters
- Relaxing validation (accepting more input formats)

**Breaking changes (require new version):**
- Removing or renaming fields
- Changing field types
- Removing endpoints
- Changing authentication schemes
- Tightening validation that rejects previously valid input

**Migration strategy:**
1. Announce deprecation with timeline (e.g., 6 months)
2. Add deprecation headers: `Deprecation: true`, `Sunset: <date>`
3. Log usage of deprecated endpoints for tracking
4. Run both versions in parallel during migration window
5. Provide SDK updates before API deprecation

### SDK Version Compatibility

- SDK versions are pinned to API versions: `@acme/analytics-sdk@2.x` → API v2
- SDK includes `X-SDK-Version` header for server-side analytics
- SDK constructor accepts `apiVersion` option for explicit control
- Compatibility matrix in SDK changelog/README
- Runtime warning if SDK detects version mismatch via API response headers

---

## B) Auth & Security

### Auth Token Structure

```json
{
  "sub": "u001",           // User ID (subject)
  "org_id": "org001",      // Organization for tenant isolation
  "role": "admin",         // User role within org (owner/admin/member/viewer)
  "permissions": ["events:read", "events:write", "metrics:read"],
  "iat": 1703260800,       // Issued at (Unix timestamp)
  "exp": 1703264400,       // Expires in 1 hour
  "jti": "unique-token-id" // JWT ID for revocation tracking
}
```

**Expiry/Refresh Strategy:**
- Access tokens: 1 hour expiry (short-lived for security)
- Refresh tokens: 7 days expiry, stored securely (httpOnly cookie or secure storage)
- Refresh flow: client requests new access token using refresh token before expiry
- Token rotation: issue new refresh token on each refresh (prevents replay attacks)

### Tenant Isolation

**API Layer:**
- `org_id` extracted from JWT claims in auth middleware
- All database queries automatically filtered by `org_id`
- API never accepts `org_id` as user input for data queries (prevents IDOR)
- Audit logging includes `org_id` for compliance

**Database Layer:**
- Row-level security (RLS) policies in PostgreSQL: `CREATE POLICY org_isolation ON events USING (org_id = current_setting('app.org_id'))`
- Composite indexes always include `org_id` as prefix
- Partition by `org_id` for physical isolation in enterprise tier

**SDK Layer:**
- API key is org-scoped (issued per organization)
- SDK doesn't expose `org_id` parameter — server derives from token
- SDK logs sanitize any accidentally captured org data

### Secrets Management & Rotation

**Secrets to manage:**
- JWT signing keys (RS256 private/public key pair)
- Database connection strings
- API keys for org authentication
- Third-party service credentials (if any)

**Rotation strategy (zero-downtime):**
1. **JWT keys:** Dual-key support — new key for signing, both keys accepted for verification during rotation window
2. **Database credentials:** Use Azure Managed Identity / AWS IAM roles instead of passwords where possible
3. **API keys:** Support multiple active keys per org with expiry dates
4. **Automation:** Azure Key Vault / AWS Secrets Manager with automatic rotation policies
5. **Process:** Key rotation triggers app restart/config reload via managed service (Container Apps revision)

---

## C) Schema Evolution

### Evolving `events.properties` Without Breaking Changes

**Problem:** `properties` is flexible JSONB, but new event types need validated structure.

**Solution: Layered validation approach**

1. **Database layer:** Keep `properties` as JSONB — no schema enforcement at DB level
   - Allows heterogeneous events to coexist
   - No migrations needed for new event types

2. **API validation layer (Pydantic):**
   ```python
   class PageViewProperties(BaseModel):
       path: str
       referrer: str | None = None
   
   class ButtonClickProperties(BaseModel):
       button_id: str
       page: str | None = None
   
   # Dynamic validation based on event_type
   EVENT_VALIDATORS = {
       "page_view": PageViewProperties,
       "button_click": ButtonClickProperties,
   }
   ```

3. **Graceful handling:**
   - Unknown event types: accept with minimal validation (backward compatible)
   - Known event types with invalid properties: return 422 with clear errors
   - Add `schema_version` field to events for versioned validation

4. **Query compatibility:**
   - Existing queries on JSONB continue to work
   - Add specific indexes for validated properties: `CREATE INDEX ON events ((properties->>'path'))`

### Event Versioning Approach

**Option chosen: `schema_version` field + event_type naming**

```json
{
  "event_type": "page_view",
  "schema_version": 2,
  "properties": { "path": "/dashboard", "session_id": "abc123" }
}
```

**Trade-offs:**

| Approach | Pros | Cons |
|----------|------|------|
| `page_view_v1`/`page_view_v2` | Simple filtering by type | Type proliferation, analytics queries need OR conditions |
| `schema_version` field | Single event type, filter by version | Requires version-aware validation logic |
| No versioning | Simplest | No way to distinguish old/new formats |

**Migration pattern:**
1. Add new version with backward-compatible defaults
2. SDK emits new version; old SDKs continue working
3. Backfill job updates old events (if needed)
4. Deprecate old version after migration window

---

## D) Observability

### Logs, Metrics, and Traces

**API Requests:**
- **Logs:** Request ID, method, path, status, duration, user_id, org_id, error details
- **Metrics:** `api_requests_total{endpoint, method, status}`, `api_request_duration_seconds`, `api_errors_total{type}`
- **Traces:** Distributed trace ID propagated via `X-Request-ID` header, spans for auth, validation, DB query, response

**SDK Usage:**
- **Logs:** (client-side) Event queue size, flush attempts, errors
- **Metrics:** `sdk_events_tracked_total`, `sdk_flush_duration_ms`, `sdk_errors_total{type}`
- **Traces:** Optional trace context in `X-Trace-ID` header for end-to-end correlation

**Background Jobs:**
- **Logs:** Job ID, type, start/end time, items processed, errors
- **Metrics:** `job_duration_seconds{job_type}`, `job_items_processed_total`, `job_failures_total`
- **Traces:** Job trace linked to triggering request if applicable

### Proposed SLOs

**1. Event Ingestion Availability**
- **SLI:** `successful_ingest_requests / total_ingest_requests`
- **Threshold:** 99.9% success rate over 30-day window
- **Why:** Core functionality — customers depend on events being captured

**2. API Latency (P99)**
- **SLI:** 99th percentile response time for `/api/v1/events` GET
- **Threshold:** P99 < 500ms
- **Why:** Dashboard responsiveness directly impacts user experience

### Runbook: "Events Not Appearing"

1. **Check ingestion logs:** Search for errors in `/api/v1/events` POST requests from the affected SDK/user
   - Filter by `org_id`, `user_id`, time range
   - Look for 4xx/5xx responses or timeout errors

2. **Verify SDK flush behavior:** Check if SDK is batching correctly
   - Network tab in browser devtools for API calls
   - SDK version compatibility with API version

3. **Check idempotency:** If retrying, ensure idempotency key isn't causing 409 rejections
   - Search logs for idempotency key conflicts

4. **Database query verification:** Run direct query to confirm events exist
   - Check if org_id filter is correct (tenant isolation issue?)
   - Verify timestamp is in expected range

5. **Cache/replication lag:** If using read replicas, check replication delay
   - Events written to primary may not yet appear on replica

---

## E) Containerization

### Docker Images for FastAPI and Next.js

**FastAPI Backend (multi-stage):**
```dockerfile
# Stage 1: Builder
FROM python:3.11-slim as builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --user -r requirements.txt

# Stage 2: Production
FROM python:3.11-slim
WORKDIR /app
COPY --from=builder /root/.local /root/.local
COPY src/api/ .
ENV PATH=/root/.local/bin:$PATH
USER nobody
EXPOSE 8000
HEALTHCHECK --interval=30s CMD curl -f http://localhost:8000/health || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Next.js Frontend (multi-stage with standalone):**
```dockerfile
# Stage 1: Dependencies
FROM node:20-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci

# Stage 2: Build
FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# Stage 3: Production
FROM node:20-alpine
WORKDIR /app
ENV NODE_ENV=production
RUN adduser -S nextjs
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
USER nextjs
EXPOSE 3000
CMD ["node", "server.js"]
```

### Nginx vs Node.js Directly

**Use nginx when:**
- Serving static exports (`next export`)
- Need advanced features: caching, compression, rate limiting, SSL termination
- Multiple backend services behind single domain
- High-traffic static assets (nginx is optimized for this)

**Use Node.js directly when:**
- Using SSR or API routes (dynamic content)
- Simpler deployment (one process)
- Need WebSocket support without nginx configuration
- Development/staging environments

### Static Export, SSR, or Hybrid for Dashboard?

**Choice: Hybrid (SSR for dashboard pages, static for marketing)**

**Reasoning:**
- Dashboard needs fresh data → SSR or client-side fetching
- Auth-protected routes don't benefit from static generation
- Marketing/docs pages can be static for performance
- Next.js App Router supports this naturally (some routes static, some dynamic)

For this analytics dashboard specifically: **Client-side rendering with API calls** is most appropriate because:
- Data changes frequently
- Auth token needed for API calls
- Real-time feel expected by users

---

## F) Frontend Auth & Token Flow

### Preferred Frontend Auth Approach

**Choice: httpOnly cookies for refresh token + short-lived access token in memory**

**Security trade-offs:**

| Threat | Mitigation |
|--------|------------|
| **XSS** | Access token in memory (not localStorage), refresh token in httpOnly cookie (not accessible via JS) |
| **CSRF** | SameSite=Strict cookies, CSRF token for state-changing requests |
| **Token theft** | Short expiry (1hr), secure/httpOnly flags, token rotation on refresh |

**Alternative (JWT in localStorage):**
- Simpler implementation
- Vulnerable to XSS (any script can steal token)
- Only acceptable if CSP is very strict

### Token Exchange Flow (OAuth → API)

1. User clicks "Login with Google"
2. Frontend redirects to Google OAuth authorization URL
3. User authenticates with Google, grants permissions
4. Google redirects back with authorization `code`
5. Frontend sends `code` to our API (`POST /auth/callback`)
6. API exchanges `code` with Google for Google access token
7. API verifies Google token, looks up/creates user in our DB
8. API issues our JWT (with org_id, role claims) + refresh token
9. API sets refresh token as httpOnly cookie, returns access token in response
10. Frontend stores access token in memory, uses for subsequent API calls

### Token Refresh in SDK Without Interruption

```typescript
class AnalyticsClient {
  private accessToken: string;
  private refreshPromise: Promise<void> | null = null;

  async request(path: string, options: RequestInit) {
    // Check if token needs refresh (e.g., <5 min to expiry)
    if (this.isTokenExpiringSoon()) {
      await this.refreshToken();
    }

    const response = await fetch(url, {
      headers: { Authorization: `Bearer ${this.accessToken}` }
    });

    // If 401, try refresh once then retry
    if (response.status === 401) {
      await this.refreshToken();
      return fetch(url, { headers: { Authorization: `Bearer ${this.accessToken}` } });
    }

    return response;
  }

  private async refreshToken() {
    // Prevent multiple simultaneous refresh calls
    if (this.refreshPromise) return this.refreshPromise;

    this.refreshPromise = (async () => {
      const response = await fetch('/auth/refresh', { credentials: 'include' });
      const { access_token } = await response.json();
      this.accessToken = access_token;
      this.refreshPromise = null;
    })();

    return this.refreshPromise;
  }
}
```

---

## G) Cloud Networking & Architecture

### Production Network Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Internet                                  │
└─────────────────────────────────────────────────────────────────┘
                              │
                    ┌─────────▼─────────┐
                    │   Azure Front Door │  (WAF, DDoS, SSL, CDN)
                    │   / AWS CloudFront │
                    └─────────┬─────────┘
                              │
┌─────────────────────────────▼─────────────────────────────────┐
│                         VNet / VPC                             │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │              Public Subnet (DMZ)                          │ │
│  │  ┌─────────────────┐    ┌─────────────────┐              │ │
│  │  │  API Gateway /  │    │   Application   │              │ │
│  │  │  Load Balancer  │    │   Gateway (WAF) │              │ │
│  │  └────────┬────────┘    └────────┬────────┘              │ │
│  └───────────┼──────────────────────┼───────────────────────┘ │
│              │                      │                          │
│  ┌───────────▼──────────────────────▼───────────────────────┐ │
│  │              Private Subnet (App Tier)                    │ │
│  │  ┌─────────────────┐    ┌─────────────────┐              │ │
│  │  │  Container Apps │    │  Container Apps │              │ │
│  │  │  (API Replicas) │    │  (Frontend)     │              │ │
│  │  └────────┬────────┘    └─────────────────┘              │ │
│  └───────────┼──────────────────────────────────────────────┘ │
│              │                                                 │
│  ┌───────────▼──────────────────────────────────────────────┐ │
│  │              Private Subnet (Data Tier)                   │ │
│  │  ┌─────────────────┐    ┌─────────────────┐              │ │
│  │  │   Azure SQL /   │    │   Redis Cache   │              │ │
│  │  │   Cosmos DB     │    │   (Optional)    │              │ │
│  │  └─────────────────┘    └─────────────────┘              │ │
│  │         ▲ Private Endpoints (no public IP)                │ │
│  └──────────────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────────────────┘
```

**Key design decisions:**

- **Private endpoints:** Database/cache only accessible via private IP within VNet
- **No public IPs on compute:** Container Apps in private subnet, only reachable via internal LB
- **API Gateway placement:** In public subnet, handles rate limiting, auth, caching
- **NSGs/Security Groups:** Whitelist only necessary ports between subnets
- **Managed Identity:** Containers authenticate to KeyVault/DB without credentials in code

---

## H) Data Platform Collaboration

### Why Data Engineering Interests Me

I'm drawn to data engineering because it represents the bridge between raw operational data and actionable insights. As a fullstack engineer, I see how data powers product decisions, but often the ETL pipelines and data models are a black box. Understanding this space would help me:
- Design better event schemas from the start (knowing downstream needs)
- Build more efficient APIs for data consumption
- Contribute to the full data lifecycle, not just the ingestion point

### Skills I'd Like to Develop

- **Data modeling:** Star schema, slowly changing dimensions, handling semi-structured data at scale
- **Streaming:** Kafka/Event Hubs for real-time pipelines, understanding exactly-once semantics
- **Orchestration:** Airflow/Prefect for workflow management, understanding DAGs and dependencies
- **Warehousing:** BigQuery/Snowflake query optimization, partitioning strategies, materialized views
- **Data quality:** Great Expectations, data contracts, schema registries

### Working with Data Platform Teams

**Shared concerns between fullstack and data engineers:**
- **Schema contracts:** What fields are required, types, allowed values
- **Event formats:** JSON structure, timestamp formats, null handling
- **Data quality:** Validation at source vs. in pipeline, handling malformed data
- **Backwards compatibility:** Adding fields without breaking downstream

**Handling schema changes with downstream dependencies:**

1. **Communicate early:** Notify data team before any schema change
2. **Use schema registry:** Publish event schemas (e.g., Avro/JSON Schema) that both teams reference
3. **Additive changes only:** Add new fields with defaults; never remove or rename
4. **Versioning:** If breaking change required, emit both old and new events during migration
5. **Documentation:** Changelog for event schemas, including deprecation notices

**Ownership of event data contract:**

**Shared ownership with clear RACI:**
- **Product eng:** Responsible for emitting events correctly, defining what to track
- **Data eng:** Accountable for downstream schema, consulted on feasibility
- **Both:** Approve schema changes via PR review on shared schema repo

In practice, a shared `analytics-contracts` repo with JSON Schema definitions works well:
- Product eng proposes changes via PR
- Data eng reviews for compatibility with warehouse schema
- CI validates both API and pipeline compatibility before merge
