"""Composite Risk Evaluation - Story 3."""
from typing import Optional, Tuple

def get_risk_level(score: float) -> str:
    """Map score to Low / Medium / High."""
    if score <= 30:
        return "Low"
    if score <= 60:
        return "Medium"
    return "High"

def get_recommendation(risk_level: str) -> str:
    """Map risk level to recommendation."""
    return {"Low": "Approve", "Medium": "Review", "High": "Suggest Alternate"}.get(
        risk_level, "Review"
    )

def composite_risk(
    capacity_score: Optional[int],
    timeline_score: Optional[int],
) -> Tuple[Optional[float], Optional[str], Optional[str]]:
    """
    Combine capacity and timeline scores.
    Returns (final_score, risk_level, recommendation).
    """
    if capacity_score is not None and timeline_score is not None:
        final = (capacity_score + timeline_score) / 2.0
    elif capacity_score is not None:
        final = float(capacity_score)
    elif timeline_score is not None:
        final = float(timeline_score)
    else:
        return (None, None, "Could not produce a recommendation.")
    level = get_risk_level(final)
    rec = get_recommendation(level)
    return (round(final, 1), level, rec)
