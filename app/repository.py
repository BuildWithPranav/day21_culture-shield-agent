from datetime import UTC, datetime, timedelta

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.orm import CommunicationEventRow, CultureBriefingRow
from app.schemas import CultureBriefing


async def insert_events(session: AsyncSession, rows: list[CommunicationEventRow]) -> int:
    """Persist communication events and return inserted row count."""

    session.add_all(rows)
    await session.commit()
    return len(rows)


async def fetch_recent_events(
    session: AsyncSession, *, hours: int = 168, team: str | None = None
) -> list[CommunicationEventRow]:
    """Fetch events inside a rolling analysis window."""

    since = datetime.now(UTC) - timedelta(hours=hours)
    stmt = select(CommunicationEventRow).where(CommunicationEventRow.created_at >= since)
    if team is not None:
        stmt = stmt.where(CommunicationEventRow.team == team)
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def insert_briefing(session: AsyncSession, briefing: CultureBriefing) -> CultureBriefing:
    """Persist a culture briefing."""

    row = CultureBriefingRow(
        team=briefing.team,
        created_at=briefing.created_at,
        psychological_safety_score=briefing.psychological_safety_score,
        burnout_index=briefing.burnout_index,
        friction_index=briefing.friction_index,
        severity=briefing.severity,
        summary=briefing.summary,
        recommendations="\n".join(briefing.recommendations),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return CultureBriefing(
        id=row.id,
        team=row.team,
        created_at=row.created_at,
        psychological_safety_score=row.psychological_safety_score,
        burnout_index=row.burnout_index,
        friction_index=row.friction_index,
        severity=row.severity,
        summary=row.summary,
        recommendations=row.recommendations.splitlines(),
    )


async def latest_briefings(session: AsyncSession, *, limit: int = 10) -> list[CultureBriefing]:
    """Return latest persisted briefings."""

    stmt = select(CultureBriefingRow).order_by(desc(CultureBriefingRow.created_at)).limit(limit)
    result = await session.execute(stmt)
    rows = result.scalars().all()
    return [
        CultureBriefing(
            id=row.id,
            team=row.team,
            created_at=row.created_at,
            psychological_safety_score=row.psychological_safety_score,
            burnout_index=row.burnout_index,
            friction_index=row.friction_index,
            severity=row.severity,
            summary=row.summary,
            recommendations=row.recommendations.splitlines(),
        )
        for row in rows
    ]
