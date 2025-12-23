-- sql/queries.sql
-- SQL queries and DDL for the Analytics Platform
-- Database: PostgreSQL (compatible with Azure SQL/Cosmos SQL API with minor adjustments)

-- =============================================================================
-- T1.1: Top 5 organizations by total event count in the last 30 days
-- =============================================================================
-- Assumptions:
-- - events table has org_id and timestamp columns
-- - organizations table has org_id, name, and plan columns
-- - Using PostgreSQL syntax; CURRENT_DATE - INTERVAL '30 days' for date arithmetic

SELECT 
    o.org_id,
    o.name AS org_name,
    o.plan,
    COUNT(e.event_id) AS total_events
FROM organizations o
LEFT JOIN events e 
    ON o.org_id = e.org_id 
    AND e.timestamp >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY o.org_id, o.name, o.plan
ORDER BY total_events DESC
LIMIT 5;

-- EXPLAIN analysis (estimated):
-- 1. Sequential scan on events with filter on timestamp (can use index on timestamp)
-- 2. Hash join with organizations on org_id
-- 3. GroupAggregate on org_id
-- 4. Sort on total_events DESC
-- 5. Limit 5
-- 
-- With proper indexes (see T1.3), this should be efficient:
-- - Index on events(org_id, timestamp) enables index scan + filter
-- - Partitioning by timestamp range further improves performance


-- =============================================================================
-- T1.2: Daily Active Users (DAU) per organization for a given date range
-- =============================================================================
-- Params: @start_date, @end_date (use prepared statement or replace with actual dates)
-- DAU = count of distinct users who triggered at least one event on that day

SELECT 
    e.org_id,
    DATE(e.timestamp) AS date,
    COUNT(DISTINCT e.user_id) AS daily_active_users
FROM events e
WHERE e.timestamp >= :start_date  -- Parameter placeholder (use $1 in psycopg2)
  AND e.timestamp < :end_date + INTERVAL '1 day'  -- Inclusive end date
GROUP BY e.org_id, DATE(e.timestamp)
ORDER BY e.org_id, date;

-- Alternative with explicit date range for testing:
-- WHERE e.timestamp >= '2025-12-15' AND e.timestamp < '2025-12-21'

-- EXPLAIN analysis:
-- 1. Index scan on events using (org_id, timestamp) composite index
-- 2. Hash aggregate for DISTINCT user_id per org_id + date
-- 3. Sort by org_id, date
--
-- For large datasets, consider:
-- - Partitioning events by month/week for partition pruning
-- - Pre-aggregating DAU in a materialized view for dashboards
-- - HyperLogLog for approximate distinct counts at scale


-- =============================================================================
-- T1.3: DDL for events table with schema evolution support
-- =============================================================================

-- Drop existing table if needed (for development only)
-- DROP TABLE IF EXISTS events;

CREATE TABLE events (
    -- Primary key: composite of org_id + event_id for tenant isolation
    -- Using UUID for event_id to support distributed ID generation
    event_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    
    -- Tenant isolation: org_id is required for all queries
    org_id          VARCHAR(50) NOT NULL,
    
    -- Core event fields
    user_id         VARCHAR(50) NOT NULL,
    event_type      VARCHAR(100) NOT NULL,
    
    -- Flexible properties stored as JSONB for schema evolution
    -- JSONB supports indexing, efficient storage, and flexible queries
    properties      JSONB NOT NULL DEFAULT '{}',
    
    -- Timestamps
    timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Optional: schema version for event type validation
    -- Allows coexistence of v1 and v2 events during migration
    schema_version  SMALLINT NOT NULL DEFAULT 1,
    
    -- Idempotency support: unique constraint on client-provided key
    idempotency_key VARCHAR(255),
    
    -- Soft delete support (optional)
    deleted_at      TIMESTAMPTZ
);

-- =============================================================================
-- Indexes for efficient querying
-- =============================================================================

-- Primary query pattern: filter by org + time range
-- This index supports T1.1, T1.2, and most dashboard queries
CREATE INDEX idx_events_org_timestamp 
    ON events (org_id, timestamp DESC);

-- Query by org + user (for user activity feeds)
CREATE INDEX idx_events_org_user 
    ON events (org_id, user_id, timestamp DESC);

-- Query by org + event_type (for event type filtering)
CREATE INDEX idx_events_org_type 
    ON events (org_id, event_type, timestamp DESC);

-- Idempotency lookup (unique constraint + index)
CREATE UNIQUE INDEX idx_events_idempotency 
    ON events (idempotency_key) 
    WHERE idempotency_key IS NOT NULL;

-- GIN index on properties for JSONB queries (optional, adds write overhead)
-- Useful if you need to query: WHERE properties @> '{"feature": "export"}'
CREATE INDEX idx_events_properties 
    ON events USING GIN (properties);

-- =============================================================================
-- Partitioning Strategy
-- =============================================================================
-- For high write throughput and efficient time-range queries, use range partitioning
-- by timestamp. PostgreSQL 12+ supports declarative partitioning.

-- Example: Monthly partitions
-- CREATE TABLE events (
--     ...
-- ) PARTITION BY RANGE (timestamp);
--
-- CREATE TABLE events_2025_12 PARTITION OF events
--     FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');
--
-- CREATE TABLE events_2026_01 PARTITION OF events
--     FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
--
-- Benefits:
-- 1. Partition pruning: queries with timestamp filter only scan relevant partitions
-- 2. Bulk deletes: DROP old partitions instead of DELETE (instant, no vacuum)
-- 3. Parallel query: each partition can be scanned in parallel
-- 4. Maintenance: VACUUM/ANALYZE per partition, not entire table
--
-- For Cosmos DB / DynamoDB:
-- - Use org_id as partition key for tenant isolation
-- - Use timestamp as sort key for time-range queries
-- - TTL on timestamp for automatic expiration of old events


-- =============================================================================
-- Schema Evolution Approach
-- =============================================================================
-- 
-- 1. JSONB properties field allows arbitrary event data without schema changes
--    - New event types can add new properties without ALTER TABLE
--    - Existing queries continue to work (missing fields return NULL)
-- 
-- 2. schema_version field enables gradual migration:
--    - v1 events: minimal validation
--    - v2 events: stricter validation at API layer
--    - Queries can filter by version: WHERE schema_version = 2
-- 
-- 3. Event type validation at API layer (not DB):
--    - Define Pydantic models per event_type in application code
--    - Validate properties based on event_type before INSERT
--    - DB remains flexible; app layer enforces structure
-- 
-- 4. For new required fields:
--    - Add with DEFAULT value to avoid breaking existing rows
--    - Backfill asynchronously if needed
--    - Example: ALTER TABLE events ADD COLUMN source VARCHAR(50) DEFAULT 'unknown';
-- 
-- Trade-offs:
-- - JSONB is ~10-20% slower than typed columns for indexed queries
-- - No compile-time schema validation in DB (must validate in app)
-- - GIN indexes on JSONB add write overhead
-- - Benefits: Zero-downtime schema changes, flexible analytics


-- =============================================================================
-- Supporting tables (for reference)
-- =============================================================================

CREATE TABLE IF NOT EXISTS organizations (
    org_id      VARCHAR(50) PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    plan        VARCHAR(50) NOT NULL DEFAULT 'free',  -- free, pro, enterprise
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    user_id     VARCHAR(50) PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    name        VARCHAR(255) NOT NULL,
    role        VARCHAR(50) NOT NULL DEFAULT 'viewer',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS user_orgs (
    user_id     VARCHAR(50) NOT NULL REFERENCES users(user_id),
    org_id      VARCHAR(50) NOT NULL REFERENCES organizations(org_id),
    role        VARCHAR(50) NOT NULL DEFAULT 'member',  -- owner, admin, member
    joined_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (user_id, org_id)
);

CREATE TABLE IF NOT EXISTS metrics (
    id          SERIAL PRIMARY KEY,
    org_id      VARCHAR(50) NOT NULL REFERENCES organizations(org_id),
    date        DATE NOT NULL,
    metric_name VARCHAR(100) NOT NULL,
    value       DECIMAL(18, 4) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (org_id, date, metric_name)
);

CREATE INDEX idx_metrics_org_date ON metrics (org_id, date);
