"""Feature Timeline Risk Engine - Story 2."""
from datetime import datetime, timedelta, time as dtime
from typing import List, Optional, Tuple

def _parse_date(d) -> Optional[datetime]:
    if d is None:
        return None
    if isinstance(d, datetime):
        return d
    try:
        return datetime.strptime(str(d).strip()[:10], "%Y-%m-%d")
    except Exception:
        try:
            return datetime.strptime(str(d).strip()[:10], "%d/%m/%Y")
        except Exception:
            return None

def _working_days_between(start: datetime, end: datetime) -> int:
    if start > end:
        return 0
    days = 0
    d = start.date()
    end_d = end.date()
    while d <= end_d:
        if d.weekday() < 5:  # Mon=0 .. Fri=4
            days += 1
        d += timedelta(days=1)
    return days

def timeline_risk_score(
    leave_start: datetime,
    leave_end: datetime,
    features: List[dict],
    release_date: Optional[datetime] = None,
    release_window_days: int = 5,
) -> Tuple[Optional[int], Optional[str], Optional[str]]:
    """
    Compute timeline risk (0-100).
    +0 outside any feature window
    +25 overlaps active feature
    +50 overlaps high-risk feature
    +70 within 5 working days of release
    Returns (score, overlapping_feature_name, risk_reason).
    """
    score = 0
    overlapping_name = None
    risk_reason = None
    leave_s = leave_start.date()
    leave_e = leave_end.date()

    for f in (features or []):
        f_start = _parse_date(f.get("feature_start") or f.get("start_date"))
        f_end = _parse_date(f.get("feature_end") or f.get("end_date"))
        if f_start is None or f_end is None:
            continue
        fs, fe = f_start.date(), f_end.date()
        overlap = not (leave_e < fs or leave_s > fe)
        if not overlap:
            continue
        overlapping_name = f.get("feature_name") or f.get("name") or "Active feature"
        risk_level = (f.get("feature_risk_level") or f.get("risk_level") or "Low").strip()
        if score < 25:
            score = 25
            risk_reason = "overlaps active feature"
        if risk_level.lower() == "high" and score < 50:
            score = 50
            risk_reason = "overlaps high-risk feature"

    if release_date and score < 70:
        rd = _parse_date(release_date)
        if rd:
            rd = rd.date()
            days_before = _working_days_between(leave_start, datetime.combine(rd, dtime.min))
            if 0 <= days_before <= release_window_days or (leave_s <= rd <= leave_e):
                score = 70
                risk_reason = "within release window"
                if overlapping_name:
                    risk_reason = f"within 5 working days of release ({overlapping_name})"

    if score == 0 and not overlapping_name:
        return (0, None, None)
    return (score, overlapping_name, risk_reason)
