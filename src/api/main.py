# src/api/main.py
# FastAPI Analytics Platform API
# Implements REST endpoints for events and metrics with CORS, logging, and OpenAPI docs.

import time
import json
import csv
import logging
import base64
import os
from datetime import datetime, date, timezone
from typing import Annotated
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, Depends, HTTPException, Header, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Handle both relative and absolute imports (for running as module vs directly)
try:
    from .schemas import (
        EventPayload,
        EventsIngestRequest,
        EventsIngestResponse,
        EventsQueryResponse,
        MetricsSummaryResponse,
        TokenClaims,
        Event,
        DailyMetrics,
    )
except ImportError:
    from schemas import (
        EventPayload,
        EventsIngestRequest,
        EventsIngestResponse,
        EventsQueryResponse,
        MetricsSummaryResponse,
        TokenClaims,
        Event,
        DailyMetrics,
    )

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)


# =============================================================================
# In-Memory Data Store
# =============================================================================
# In production, this would be a database. For this assessment, we load sample data.

class DataStore:
    """In-memory data store for events, metrics, users, and organizations."""
    
    def __init__(self):
        self.events: list[dict] = []
        self.metrics: list[dict] = []
        self.organizations: dict[str, dict] = {}
        self.users: dict[str, dict] = {}
        self.user_orgs: list[dict] = []
        self.idempotency_keys: dict[str, dict] = {}  # key -> response
    
    def load_sample_data(self, data_dir: Path):
        """Load sample data from CSV and NDJSON files."""
        
        # Load organizations
        orgs_file = data_dir / "organizations.csv"
        if orgs_file.exists():
            with open(orgs_file) as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.organizations[row["org_id"]] = row
            logger.info(f"Loaded {len(self.organizations)} organizations")
        
        # Load users
        users_file = data_dir / "users.csv"
        if users_file.exists():
            with open(users_file) as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.users[row["user_id"]] = row
            logger.info(f"Loaded {len(self.users)} users")
        
        # Load user_orgs
        user_orgs_file = data_dir / "user_orgs.csv"
        if user_orgs_file.exists():
            with open(user_orgs_file) as f:
                reader = csv.DictReader(f)
                self.user_orgs = list(reader)
            logger.info(f"Loaded {len(self.user_orgs)} user-org relationships")
        
        # Load events from NDJSON
        events_file = data_dir / "events.ndjson"
        if events_file.exists():
            with open(events_file) as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            event = json.loads(line)
                            self.events.append(event)
                        except json.JSONDecodeError:
                            pass
            # Sort events by timestamp descending (newest first)
            self.events.sort(key=lambda e: e.get("timestamp", ""), reverse=True)
            logger.info(f"Loaded {len(self.events)} events")
        
        # Load metrics
        metrics_file = data_dir / "metrics.csv"
        if metrics_file.exists():
            with open(metrics_file) as f:
                reader = csv.DictReader(f)
                for row in reader:
                    row["value"] = float(row["value"]) if row.get("value") else 0
                    self.metrics.append(row)
            logger.info(f"Loaded {len(self.metrics)} metrics")


# Global data store instance
data_store = DataStore()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    logger.info("Starting Analytics API...")
    
    # Load sample data
    # Try multiple possible locations for sample_data
    possible_paths = [
        Path(__file__).parent.parent.parent / "sample_data",  # src/api -> project root
        Path("sample_data"),
        Path(__file__).parent.parent.parent.parent / "sample_data",
    ]
    
    for data_dir in possible_paths:
        if data_dir.exists():
            data_store.load_sample_data(data_dir)
            break
    else:
        logger.warning("Sample data directory not found")
    
    yield
    
    logger.info("Shutting down Analytics API...")


app = FastAPI(
    title="Analytics Platform API",
    description="REST API for event ingestion and metrics aggregation",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",      # Swagger UI
    redoc_url="/redoc",    # ReDoc
    openapi_url="/openapi.json",
)

# =============================================================================
# CORS Middleware
# =============================================================================
# Configure origins from environment variable for dev/staging/prod
ALLOWED_ORIGINS = os.environ.get("CORS_ORIGINS", "").split(",") if os.environ.get("CORS_ORIGINS") else [
    "http://localhost:3000",    # Next.js dev
    "http://localhost:3001",    # Alternative dev port
    "http://127.0.0.1:3000",
    "http://127.0.0.1:3001",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Request Logging Middleware
# =============================================================================
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests with method, path, status, and duration."""
    start_time = time.perf_counter()

    response = await call_next(request)

    duration_ms = (time.perf_counter() - start_time) * 1000
    logger.info(
        f"{request.method} {request.url.path} "
        f"status={response.status_code} "
        f"duration={duration_ms:.2f}ms"
    )

    return response


# =============================================================================
# Auth Dependency
# =============================================================================
async def verify_token(
    authorization: Annotated[str | None, Header()] = None
) -> TokenClaims:
    """
    Validate JWT token from Authorization header.
    Extract org_id from token claims for tenant isolation.

    NOTE: This is a mock implementation for the assessment.
    In production, use python-jose to verify JWT signature and expiry.
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = authorization.split(" ")[1]

    # Mock token parsing: In production, decode and verify JWT
    # For now, we'll parse a simple base64-encoded JSON or use defaults
    try:
        # Try to decode as base64 JSON (for testing flexibility)
        decoded = base64.b64decode(token).decode("utf-8")
        claims = json.loads(decoded)
        return TokenClaims(
            sub=claims.get("sub", "u001"),
            org_id=claims.get("org_id", "org001"),
            role=claims.get("role", "admin"),
            iat=claims.get("iat", int(time.time())),
            exp=claims.get("exp", int(time.time()) + 3600),
        )
    except Exception:
        # Default mock claims for any token
        return TokenClaims(
            sub="u001",
            org_id="org001",
            role="admin",
            iat=int(time.time()),
            exp=int(time.time()) + 3600,
        )


# Annotated dependency for cleaner endpoint signatures
CurrentUser = Annotated[TokenClaims, Depends(verify_token)]


# =============================================================================
# Health Check
# =============================================================================
@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for load balancers and monitoring."""
    return {
        "status": "ok",
        "timestamp": time.time(),
        "data": {
            "events_count": len(data_store.events),
            "orgs_count": len(data_store.organizations),
        }
    }


# =============================================================================
# Events API
# =============================================================================

def generate_event_id() -> str:
    """Generate a unique event ID."""
    import uuid
    return f"evt_{uuid.uuid4().hex[:12]}"


def encode_cursor(event_id: str, timestamp: str) -> str:
    """Encode cursor as base64 JSON."""
    cursor_data = {"event_id": event_id, "timestamp": timestamp}
    return base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()


def decode_cursor(cursor: str) -> dict | None:
    """Decode cursor from base64 JSON."""
    try:
        return json.loads(base64.urlsafe_b64decode(cursor).decode())
    except Exception:
        return None


@app.post(
    "/api/v1/events",
    response_model=EventsIngestResponse,
    status_code=201,
    tags=["Events"],
    summary="Ingest events",
    description="Ingest a batch of 1-100 events with idempotency support.",
)
async def ingest_events(
    request: EventsIngestRequest,
    user: CurrentUser,
    x_idempotency_key: Annotated[str | None, Header()] = None,
):
    """
    Ingest events with idempotency.

    - Validates payload schema via Pydantic
    - Checks idempotency key to prevent duplicate processing
    - Associates events with org_id from auth token
    """
    # Check idempotency key
    if x_idempotency_key and x_idempotency_key in data_store.idempotency_keys:
        raise HTTPException(
            status_code=409,
            detail="Duplicate request - idempotency key already processed",
        )

    # Validate batch size (Pydantic handles min/max, but double-check)
    if len(request.events) < 1 or len(request.events) > 100:
        raise HTTPException(
            status_code=400,
            detail="Batch must contain 1-100 events",
        )

    # Store events with org_id from token
    org_id = user.org_id
    
    for event in request.events:
        new_event = {
            "event_id": generate_event_id(),
            "org_id": org_id,
            "user_id": event.user_id,
            "event_type": event.event_type,
            "properties": event.properties,
            "timestamp": event.timestamp.isoformat() if event.timestamp else datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        # Insert at beginning (newest first)
        data_store.events.insert(0, new_event)

    response = EventsIngestResponse(
        accepted=len(request.events),
        org_id=org_id,
    )

    # Store idempotency key
    if x_idempotency_key:
        data_store.idempotency_keys[x_idempotency_key] = response.model_dump()

    return response


@app.get(
    "/api/v1/events",
    response_model=EventsQueryResponse,
    tags=["Events"],
    summary="Query events",
    description="Query events with filters and cursor-based pagination.",
)
async def query_events(
    user: CurrentUser,
    user_id: Annotated[str | None, Query(description="Filter by user ID")] = None,
    event_type: Annotated[str | None, Query(description="Filter by event type")] = None,
    start_date: Annotated[str | None, Query(description="Start date (ISO 8601)")] = None,
    end_date: Annotated[str | None, Query(description="End date (ISO 8601)")] = None,
    cursor: Annotated[str | None, Query(description="Pagination cursor")] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Results per page")] = 50,
):
    """
    Query events with cursor-based pagination.

    - org_id is automatically filtered from auth token (tenant isolation)
    - Cursor is opaque to client, encodes last seen event_id/timestamp
    - Returns has_more flag to indicate if more results exist
    """
    org_id = user.org_id

    # Filter events by org_id (tenant isolation)
    filtered_events = [e for e in data_store.events if e.get("org_id") == org_id]
    
    # Apply filters
    if user_id:
        filtered_events = [e for e in filtered_events if e.get("user_id") == user_id]
    
    if event_type:
        filtered_events = [e for e in filtered_events if e.get("event_type") == event_type]
    
    if start_date:
        filtered_events = [e for e in filtered_events if e.get("timestamp", "") >= start_date]
    
    if end_date:
        # Include events up to end of end_date
        end_datetime = end_date + "T23:59:59Z" if "T" not in end_date else end_date
        filtered_events = [e for e in filtered_events if e.get("timestamp", "") <= end_datetime]
    
    # Apply cursor (find position after cursor)
    start_index = 0
    if cursor:
        cursor_data = decode_cursor(cursor)
        if cursor_data:
            cursor_event_id = cursor_data.get("event_id")
            # Find the index of the cursor event
            for i, event in enumerate(filtered_events):
                if event.get("event_id") == cursor_event_id:
                    start_index = i + 1
                    break
    
    # Get page of results (limit + 1 to check has_more)
    page_events = filtered_events[start_index:start_index + limit + 1]
    
    has_more = len(page_events) > limit
    if has_more:
        page_events = page_events[:limit]
    
    # Generate next cursor
    next_cursor = None
    if has_more and page_events:
        last_event = page_events[-1]
        next_cursor = encode_cursor(last_event["event_id"], last_event.get("timestamp", ""))
    
    # Convert to response model
    events_data = [
        Event(
            event_id=e["event_id"],
            org_id=e["org_id"],
            user_id=e["user_id"],
            event_type=e["event_type"],
            properties=e.get("properties", {}),
            timestamp=datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00")),
        )
        for e in page_events
    ]

    return EventsQueryResponse(
        data=events_data,
        cursor=next_cursor,
        has_more=has_more,
    )


# =============================================================================
# Metrics API
# =============================================================================
@app.get(
    "/api/v1/metrics/summary",
    response_model=MetricsSummaryResponse,
    tags=["Metrics"],
    summary="Get metrics summary",
    description="Get aggregated metrics for an organization within a date range.",
)
async def get_metrics_summary(
    user: CurrentUser,
    start_date: Annotated[str, Query(description="Start date (YYYY-MM-DD)")],
    end_date: Annotated[str, Query(description="End date (YYYY-MM-DD)")],
    metrics: Annotated[list[str] | None, Query(description="Metric names to include")] = None,
):
    """
    Get metrics summary with daily breakdown and totals.

    - org_id from auth token ensures tenant isolation
    - Optional metrics filter to include only specific metrics
    """
    org_id = user.org_id

    # Filter metrics by org_id and date range
    filtered_metrics = [
        m for m in data_store.metrics
        if m.get("org_id") == org_id
        and start_date <= m.get("date", "") <= end_date
    ]
    
    # Apply metrics filter if specified
    if metrics:
        filtered_metrics = [m for m in filtered_metrics if m.get("metric_name") in metrics]
    
    # Group by date
    daily_data: dict[str, dict[str, float]] = {}
    totals: dict[str, float] = {}
    
    for m in filtered_metrics:
        date_str = m.get("date", "")
        metric_name = m.get("metric_name", "")
        value = float(m.get("value", 0))
        
        if date_str not in daily_data:
            daily_data[date_str] = {}
        
        daily_data[date_str][metric_name] = value
        totals[metric_name] = totals.get(metric_name, 0) + value
    
    # Convert to response format
    data = [
        DailyMetrics(date=date_str, metrics=metrics_dict)
        for date_str, metrics_dict in sorted(daily_data.items())
    ]

    return MetricsSummaryResponse(
        data=data,
        totals=totals,
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
