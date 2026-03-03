"""Team Capacity Risk Engine - Story 1."""
from datetime import datetime
from typing import Optional

def capacity_risk_score(
    total_team_members: int,
    approved_leaves_in_window: int,
    new_leave_request_count: int,
    minimum_required: int,
) -> Optional[int]:
    """
    Compute capacity risk (0-100).
    Capacity fully available: +0
    Reduced but >= min: +20
    At minimum threshold: +40
    Below minimum: +70
    """
    available_after = total_team_members - approved_leaves_in_window - new_leave_request_count
    if available_after > minimum_required:
        return 20  # reduced but above threshold
    if available_after == minimum_required:
        return 40  # at threshold
    if available_after < minimum_required:
        return 70  # below threshold
    return 0  # fully available (no reduction)
