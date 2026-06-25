from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class Source(StrEnum):
    """Supported public communication sources."""

    slack = "slack"
    teams = "teams"
    jira = "jira"
    asana = "asana"
    github = "github"
    manual = "manual"


class CommunicationEventIn(BaseModel):
    """Incoming communication event from a public workplace system."""

    source: Source
    channel: str = Field(min_length=1, max_length=128)
    author_id: str = Field(min_length=1, max_length=256)
    text: str = Field(min_length=1, max_length=8000)
    created_at: datetime
    recipient_id: str | None = Field(default=None, max_length=256)
    manager_id: str | None = Field(default=None, max_length=256)
    team: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("text")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Normalize input text and reject empty messages after trimming."""

        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("text cannot be blank")
        return normalized


class BatchIngestRequest(BaseModel):
    """Batch event ingestion payload."""

    events: list[CommunicationEventIn] = Field(min_length=1, max_length=500)


class ToneScores(BaseModel):
    """Validated tone analysis scores in the 0-1 range."""

    tone_score: float = Field(ge=0.0, le=1.0)
    aggression_score: float = Field(ge=0.0, le=1.0)
    anxiety_score: float = Field(ge=0.0, le=1.0)
    dismissiveness_score: float = Field(ge=0.0, le=1.0)


class IngestResponse(BaseModel):
    """Response returned after event ingestion."""

    inserted: int


class CultureBriefing(BaseModel):
    """Aggregate culture briefing safe for executive/HR consumption."""

    id: int | None = None
    team: str | None
    created_at: datetime
    psychological_safety_score: float = Field(ge=0.0, le=1.0)
    burnout_index: float = Field(ge=0.0, le=1.0)
    friction_index: float = Field(ge=0.0, le=1.0)
    severity: str
    summary: str
    recommendations: list[str]
