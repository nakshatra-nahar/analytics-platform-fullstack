# WORKLOG.md

## Time Spent

- **Environment setup:** ~10 min
  - Reviewing project structure
  - Understanding existing scaffolding

- **Tasks:**
  - `1) SQL & Schema Design` — ~15 min
    - T1.1: Top 5 orgs query with JOIN
    - T1.2: DAU query with DISTINCT
    - T1.3: Events DDL with JSONB, indexes, partitioning notes
  
  - `2) Backend API` — ~30 min
    - In-memory data store loading from sample files
    - Cursor-based pagination implementation
    - Metrics summary endpoint
    - Auth middleware (mock JWT)
    - Idempotency handling
  
  - `3) Frontend SDK` — ~15 min (mostly scaffolded)
    - Verified existing client.ts implementation
    - Reviewed React hooks in react.tsx
    - SDK tests already comprehensive
  
  - `4) Next.js Integration` — ~20 min
    - Updated sdk-stub.tsx to make real API calls
    - Added Next.js config files (next.config.js, tailwind.config.js)
    - Verified component integration
  
  - `5) Infrastructure` — ~10 min
    - Reviewed existing Terraform (already comprehensive)
    - Both Azure and AWS configurations complete
  
  - `6) Written Responses` — ~35 min
    - A) API Design & Evolution
    - B) Auth & Security
    - C) Schema Evolution
    - D) Observability
    - E) Containerization
    - F) Frontend Auth & Token Flow
    - G) Cloud Networking & Architecture
    - H) Data Platform Collaboration
  
  - `7) Optional: Docker/Helm` — ~20 min
    - Completed api.Dockerfile (multi-stage, non-root user, health check)
    - Completed app.Dockerfile (multi-stage, Next.js SSR)
    - Completed Helm chart templates (deployments, services, HPA, PDB)
    - Updated values.yaml with production-ready defaults
    - Added security contexts and resource limits

**Total time:** 2.6 hours (2 hours 36 minutes) — including optional Task 7

---

## AI Usage

**Note on AI vs Human-written code:**
- Core logic (cursor pagination, idempotency handling, JSONB schema design) was human-directed and human implementation
- Written responses (answers.md) were human-drafted 
- Test cases were human-specified written by AI

AI assistance was used:

- **Environment setup:** Analyzed project structure and identified what needed implementation vs. what was scaffolded

- **Tasks:**
  - `1) SQL & Schema Design`
    - Queries written with AI suggestions for PostgreSQL syntax
  
  - `2) Backend API`
    - AI suggested base64 JSON for cursor format
  
  - `3) Frontend SDK`
    - Minimal AI usage — reviewed existing implementation
  
  - `4) Next.js Integration`
    - Generated config files from templates
  
  - `5) Infrastructure`
    - Minimal AI usage
  
  - `6) Written Responses`
    - AI helped structure comprehensive answers
    - ASCII diagrams for architecture (Section G)
    - Code examples for token refresh flow (Section F)
    - Table comparisons for trade-offs
  
  - `7) Docker/Helm`
    - Helm template patterns (helpers, conditionals)

---

## Notes

- The existing scaffolding was well-structured — focused on completing TODOs rather than restructuring
- In-memory data store chosen for simplicity; would use PostgreSQL/Cosmos DB in production
- JWT verification is mocked but structured to swap in real verification easily
- SDK tests cover the key requirements (batching, cursor iteration)
- Docker/Helm completed with production-ready configurations (security hardened, health checks, autoscaling)

---

Submitted: 2025-12-23
