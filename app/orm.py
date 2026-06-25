from datetime import UTC, datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class CommunicationEventRow(Base):
    """Persisted workplace communication event with pseudonymized identities."""

    __tablename__ = "communication_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(32), index=True)
    channel: Mapped[str] = mapped_column(String(128), index=True)
    author_hash: Mapped[str] = mapped_column(String(128), index=True)
    recipient_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    manager_hash: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    team: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True
    )
    tone_score: Mapped[float] = mapped_column(Float)
    aggression_score: Mapped[float] = mapped_column(Float)
    anxiety_score: Mapped[float] = mapped_column(Float)
    dismissiveness_score: Mapped[float] = mapped_column(Float)


class CultureBriefingRow(Base):
    """Persisted aggregate culture risk briefing."""

    __tablename__ = "culture_briefings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), index=True
    )
    psychological_safety_score: Mapped[float] = mapped_column(Float)
    burnout_index: Mapped[float] = mapped_column(Float)
    friction_index: Mapped[float] = mapped_column(Float)
    severity: Mapped[str] = mapped_column(String(24))
    summary: Mapped[str] = mapped_column(Text)
    recommendations: Mapped[str] = mapped_column(Text)
