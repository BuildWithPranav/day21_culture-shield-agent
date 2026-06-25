from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

import structlog
from fastapi import Depends, FastAPI, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session, init_db
from app.repository import latest_briefings
from app.schemas import BatchIngestRequest, CultureBriefing, IngestResponse
from app.service import CultureShieldService

structlog.configure(processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()])
logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize service dependencies on startup."""

    await init_db()
    await logger.ainfo("culture_shield_started")
    yield


app = FastAPI(
    title="Culture Shield Agent",
    version="0.1.0",
    description="Privacy-first aggregate culture risk analysis for public workplace communications.",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> dict[str, str]:
    """Return liveness status."""

    return {"status": "ok"}


@app.post("/events/ingest", response_model=IngestResponse)
async def ingest_events(
    payload: BatchIngestRequest, session: AsyncSession = Depends(get_session)
) -> IngestResponse:
    """Ingest public communication events from Slack/Teams/Jira/Asana connectors."""

    service = CultureShieldService(session)
    inserted = await service.ingest_batch(payload)
    return IngestResponse(inserted=inserted)


@app.post("/analysis/run", response_model=CultureBriefing)
async def run_analysis(
    team: str | None = Query(default=None, max_length=128),
    hours: int = Query(default=168, ge=1, le=2160),
    session: AsyncSession = Depends(get_session),
) -> CultureBriefing:
    """Generate a private aggregate culture briefing for HR/CEO review."""

    service = CultureShieldService(session)
    return await service.generate_briefing(team=team, hours=hours)


@app.get("/briefings/latest", response_model=list[CultureBriefing])
async def get_latest_briefings(
    limit: int = Query(default=10, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
) -> list[CultureBriefing]:
    """Return recent aggregate culture briefings."""

    return await latest_briefings(session, limit=limit)
