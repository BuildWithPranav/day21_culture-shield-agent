from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.analyzers import analyze_tone, compute_aggregate_signals, is_late_night
from app.config import get_settings
from app.orm import CommunicationEventRow
from app.privacy import pseudonymize_identity
from app.repository import fetch_recent_events, insert_briefing, insert_events
from app.schemas import BatchIngestRequest, CultureBriefing, CommunicationEventIn

logger = structlog.get_logger(__name__)


class CultureShieldService:
    """Application service for ingestion and aggregate culture-risk analysis."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.settings = get_settings()

    async def ingest_batch(self, payload: BatchIngestRequest) -> int:
        """Analyze, pseudonymize, and persist a batch of communication events."""

        rows = [self._event_to_row(event) for event in payload.events]
        inserted = await insert_events(self.session, rows)
        await logger.ainfo("events_ingested", inserted=inserted)
        return inserted

    async def generate_briefing(self, *, team: str | None = None, hours: int = 168) -> CultureBriefing:
        """Generate and persist a CEO/HR-safe aggregate culture briefing."""

        rows = await fetch_recent_events(self.session, hours=hours, team=team)
        if len(rows) < self.settings.min_events_for_briefing:
            summary = (
                f"Insufficient signal volume: {len(rows)} events in the last {hours} hours. "
                "No alert should be issued until the minimum sample threshold is met."
            )
            briefing = CultureBriefing(
                team=team,
                created_at=datetime.now(UTC),
                psychological_safety_score=1.0,
                burnout_index=0.0,
                friction_index=0.0,
                severity="insufficient_data",
                summary=summary,
                recommendations=[
                    "Continue passive aggregate monitoring.",
                    "Do not infer individual behavior from this sample.",
                ],
            )
            return await insert_briefing(self.session, briefing)

        events = [
            {
                "author_hash": row.author_hash,
                "recipient_hash": row.recipient_hash,
                "manager_hash": row.manager_hash,
                "tone_score": row.tone_score,
                "aggression_score": row.aggression_score,
                "anxiety_score": row.anxiety_score,
                "dismissiveness_score": row.dismissiveness_score,
                "is_late_night": is_late_night(row.created_at),
            }
            for row in rows
        ]
        signals = compute_aggregate_signals(events)
        severity = self._severity(signals.psychological_safety_score, signals.burnout_index, signals.friction_index)
        summary = self._summary(team, hours, len(rows), signals, severity)
        recommendations = self._recommendations(signals)
        briefing = CultureBriefing(
            team=team,
            created_at=datetime.now(UTC),
            psychological_safety_score=round(signals.psychological_safety_score, 4),
            burnout_index=round(signals.burnout_index, 4),
            friction_index=round(signals.friction_index, 4),
            severity=severity,
            summary=summary,
            recommendations=recommendations,
        )
        return await insert_briefing(self.session, briefing)

    def _event_to_row(self, event: CommunicationEventIn) -> CommunicationEventRow:
        scores = analyze_tone(event.text)
        return CommunicationEventRow(
            source=event.source.value,
            channel=event.channel,
            author_hash=pseudonymize_identity(event.author_id) or "",
            recipient_hash=pseudonymize_identity(event.recipient_id),
            manager_hash=pseudonymize_identity(event.manager_id),
            team=event.team,
            text=event.text,
            created_at=event.created_at,
            tone_score=scores.tone_score,
            aggression_score=scores.aggression_score,
            anxiety_score=scores.anxiety_score,
            dismissiveness_score=scores.dismissiveness_score,
        )

    @staticmethod
    def _severity(safety: float, burnout: float, friction: float) -> str:
        if safety < 0.45 or burnout > 0.65 or friction > 0.55:
            return "critical"
        if safety < 0.65 or burnout > 0.40 or friction > 0.35:
            return "elevated"
        return "normal"

    @staticmethod
    def _summary(team: str | None, hours: int, count: int, signals: object, severity: str) -> str:
        target = team or "all monitored public channels"
        return (
            f"Culture Shield briefing for {target}: severity={severity}. "
            f"Analyzed {count} public communication events over {hours} hours. "
            f"Psychological safety score={signals.psychological_safety_score:.2f}, "
            f"burnout index={signals.burnout_index:.2f}, friction index={signals.friction_index:.2f}, "
            f"late-night ratio={signals.late_night_ratio:.2f}, participation concentration risk="
            f"{signals.silence_risk:.2f}."
        )

    @staticmethod
    def _recommendations(signals: object) -> list[str]:
        recommendations = [
            "Treat this as an aggregate early-warning signal, not a disciplinary record.",
            "Have HR validate context manually before any intervention.",
        ]
        if signals.friction_index > 0.35:
            recommendations.append(
                "Run a proactive manager enablement check-in focused on timeline pressure, feedback tone, and decision clarity."
            )
        if signals.burnout_index > 0.40:
            recommendations.append(
                "Audit workload, on-call load, meeting debt, and late-night work norms this week."
            )
        if signals.silence_risk > 0.35:
            recommendations.append(
                "Check whether normally active contributors have stopped participating; ask open-ended questions in 1:1s."
            )
        if not signals.top_friction_pairs:
            recommendations.append("No repeated high-friction manager/report pair reached the minimum evidence threshold.")
        else:
            recommendations.append(
                "Repeated high-friction interaction patterns exist. Review pseudonymized evidence with HR governance before naming individuals."
            )
        return recommendations
