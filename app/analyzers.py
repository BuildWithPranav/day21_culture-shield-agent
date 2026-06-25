import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime

from app.config import get_settings
from app.schemas import ToneScores

AGGRESSIVE_TERMS = {
    "ridiculous", "unacceptable", "obviously", "pathetic", "stupid", "idiotic",
    "failure", "lazy", "incompetent", "nonsense", "what were you thinking", "fix this now",
    "asap", "urgent", "blocked because of you", "your fault",
}
DISMISSIVE_TERMS = {
    "whatever", "not my problem", "already explained", "read the docs", "just do it",
    "stop arguing", "no excuses", "this is basic", "we discussed this", "drop it",
}
ANXIETY_TERMS = {
    "panic", "fire", "critical", "emergency", "disaster", "we are doomed", "late again",
    "can't sleep", "weekend", "tonight", "all night", "burned out", "overwhelmed",
}
POSITIVE_TERMS = {
    "thanks", "thank you", "appreciate", "good catch", "nice work", "great", "helpful",
    "agree", "support", "reasonable", "let's clarify", "no worries", "well done",
}
QUESTION_OR_COLLAB_TERMS = {"could", "would", "can we", "what do you think", "proposal", "suggest"}


@dataclass(frozen=True)
class AggregateSignals:
    """Aggregate signals derived from a rolling event window."""

    psychological_safety_score: float
    burnout_index: float
    friction_index: float
    silence_risk: float
    late_night_ratio: float
    top_friction_pairs: list[tuple[str, str, float]]


def _contains_phrase(text: str, phrase: str) -> bool:
    return phrase in text if " " in phrase else bool(re.search(rf"\b{re.escape(phrase)}\b", text))


def _lexicon_score(text: str, terms: set[str]) -> float:
    lower = text.lower()
    hits = sum(1 for term in terms if _contains_phrase(lower, term))
    exclamation_boost = min(text.count("!") * 0.08, 0.24)
    caps_tokens = [token for token in text.split() if len(token) > 3 and token.isupper()]
    caps_boost = min(len(caps_tokens) * 0.07, 0.21)
    return min(1.0, (hits / 4.0) + exclamation_boost + caps_boost)


def analyze_tone(text: str) -> ToneScores:
    """Score message tone using deterministic lexicons.

    This intentionally avoids claiming clinical diagnosis. Scores are operational risk signals,
    not employee labels.
    """

    aggression = _lexicon_score(text, AGGRESSIVE_TERMS)
    dismissiveness = _lexicon_score(text, DISMISSIVE_TERMS)
    anxiety = _lexicon_score(text, ANXIETY_TERMS)
    positivity = _lexicon_score(text, POSITIVE_TERMS)
    collaboration = _lexicon_score(text, QUESTION_OR_COLLAB_TERMS)
    risk = min(1.0, aggression * 0.42 + dismissiveness * 0.30 + anxiety * 0.20)
    protective = min(0.35, positivity * 0.25 + collaboration * 0.15)
    tone_score = max(0.0, min(1.0, 1.0 - risk + protective))
    return ToneScores(
        tone_score=tone_score,
        aggression_score=aggression,
        anxiety_score=anxiety,
        dismissiveness_score=dismissiveness,
    )


def is_late_night(timestamp: datetime) -> bool:
    """Return true if timestamp falls inside the configured late-night window."""

    settings = get_settings()
    hour = timestamp.hour
    if settings.late_night_start_hour > settings.late_night_end_hour:
        return hour >= settings.late_night_start_hour or hour < settings.late_night_end_hour
    return settings.late_night_start_hour <= hour < settings.late_night_end_hour


def compute_aggregate_signals(events: list[dict[str, object]]) -> AggregateSignals:
    """Compute aggregate culture metrics from analyzed communication events."""

    if not events:
        return AggregateSignals(1.0, 0.0, 0.0, 0.0, 0.0, [])

    count = len(events)
    avg_tone = sum(float(event["tone_score"]) for event in events) / count
    avg_aggression = sum(float(event["aggression_score"]) for event in events) / count
    avg_anxiety = sum(float(event["anxiety_score"]) for event in events) / count
    avg_dismissive = sum(float(event["dismissiveness_score"]) for event in events) / count
    late_night_ratio = sum(1 for event in events if bool(event["is_late_night"])) / count

    author_counts: Counter[str] = Counter(str(event["author_hash"]) for event in events)
    silence_risk = _compute_silence_risk(author_counts)
    friction_pairs = _compute_friction_pairs(events)

    friction_index = min(1.0, avg_aggression * 0.45 + avg_dismissive * 0.35 + len(friction_pairs) * 0.05)
    burnout_index = min(1.0, avg_anxiety * 0.55 + late_night_ratio * 0.35 + silence_risk * 0.10)
    psychological_safety_score = max(
        0.0,
        min(1.0, avg_tone - friction_index * 0.22 - burnout_index * 0.18 - silence_risk * 0.10),
    )
    return AggregateSignals(
        psychological_safety_score=psychological_safety_score,
        burnout_index=burnout_index,
        friction_index=friction_index,
        silence_risk=silence_risk,
        late_night_ratio=late_night_ratio,
        top_friction_pairs=friction_pairs[:5],
    )


def _compute_silence_risk(author_counts: Counter[str]) -> float:
    """Estimate participation concentration using normalized entropy."""

    total = sum(author_counts.values())
    if total <= 1 or len(author_counts) <= 1:
        return 0.0
    entropy = -sum((count / total) * math.log(count / total) for count in author_counts.values())
    max_entropy = math.log(len(author_counts))
    participation_health = entropy / max_entropy if max_entropy else 1.0
    return max(0.0, min(1.0, 1.0 - participation_health))


def _compute_friction_pairs(events: list[dict[str, object]]) -> list[tuple[str, str, float]]:
    """Find repeated high-friction manager/report interaction pairs."""

    pair_scores: dict[tuple[str, str], list[float]] = defaultdict(list)
    for event in events:
        manager_hash = event.get("manager_hash")
        recipient_hash = event.get("recipient_hash") or event.get("author_hash")
        if not manager_hash or not recipient_hash:
            continue
        score = (
            float(event["aggression_score"]) * 0.45
            + float(event["dismissiveness_score"]) * 0.35
            + float(event["anxiety_score"]) * 0.20
        )
        if score >= 0.18:
            pair_scores[(str(manager_hash), str(recipient_hash))].append(score)
    ranked = [
        (manager, recipient, min(1.0, sum(scores) / len(scores) + min(len(scores), 10) * 0.03))
        for (manager, recipient), scores in pair_scores.items()
        if len(scores) >= 2
    ]
    return sorted(ranked, key=lambda item: item[2], reverse=True)
