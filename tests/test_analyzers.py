from datetime import datetime

from app.analyzers import analyze_tone, compute_aggregate_signals


def test_aggressive_message_scores_lower_than_supportive_message() -> None:
    aggressive = analyze_tone("This is unacceptable. Fix this now, no excuses!")
    supportive = analyze_tone("Thanks, good catch. Can we clarify scope together?")
    assert aggressive.tone_score < supportive.tone_score
    assert aggressive.aggression_score > supportive.aggression_score


def test_aggregate_signals_detect_burnout_and_friction() -> None:
    events = [
        {
            "author_hash": "a",
            "recipient_hash": "b",
            "manager_hash": "m",
            "tone_score": 0.4,
            "aggression_score": 0.5,
            "anxiety_score": 0.4,
            "dismissiveness_score": 0.5,
            "is_late_night": True,
        },
        {
            "author_hash": "m",
            "recipient_hash": "b",
            "manager_hash": "m",
            "tone_score": 0.35,
            "aggression_score": 0.6,
            "anxiety_score": 0.3,
            "dismissiveness_score": 0.4,
            "is_late_night": True,
        },
    ]
    signals = compute_aggregate_signals(events)
    assert signals.burnout_index > 0.4
    assert signals.friction_index > 0.3
    assert signals.psychological_safety_score < 0.5
