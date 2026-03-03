"""Policy Compliance Validation - Story 4."""
from datetime import datetime
from typing import List, Optional, Tuple

def _parse_dt(s) -> Optional[datetime]:
    if s is None:
        return None
    if isinstance(s, datetime):
        return s
    try:
        return datetime.strptime(str(s).strip()[:10], "%Y-%m-%d")
    except Exception:
        try:
            return datetime.strptime(str(s).strip()[:10], "%d/%m/%Y")
        except Exception:
            return None

def _adjacent(d1_start, d1_end, d2_start, d2_end, gap_days: int = 1):
    """Check if two ranges are adjacent within gap_days."""
    from datetime import timedelta
    a, b = _parse_dt(d1_start), _parse_dt(d1_end)
    c, d = _parse_dt(d2_start), _parse_dt(d2_end)
    if not all([a, b, c, d]):
        return False
    a, b, c, d = a.date(), b.date(), c.date(), d.date()
    # d2 immediately after d1
    if c - b <= timedelta(days=gap_days) and c > b:
        return True
    # d2 immediately before d1
    if a - d <= timedelta(days=gap_days) and a > d:
        return True
    return False

def _overlap(d1_start, d1_end, d2_start, d2_end) -> bool:
    a, b = _parse_dt(d1_start), _parse_dt(d1_end)
    c, d = _parse_dt(d2_start), _parse_dt(d2_end)
    if not all([a, b, c, d]):
        return False
    return not (b < c or d < a)

def policy_checks(
    leave_start,
    leave_end,
    leave_balance: Optional[float],
    required_balance: float,
    existing_leaves: List[dict],
) -> Tuple[bool, Optional[int], List[str], List[dict]]:
    """
    Returns (passed, extra_risk_score, violations, overlapping_leaves).
    overlapping_leaves: list of existing leave records that overlap the requested period (for display).
    """
    violations = []
    extra_risk = 0
    overlapping_leaves: List[dict] = []
    req_s, req_e = _parse_dt(leave_start), _parse_dt(leave_end)
    if not req_s or not req_e:
        return (False, 30, ["Invalid leave dates."], [])

    if leave_balance is not None and required_balance > 0:
        days_req = (req_e - req_s).days + 1
        if leave_balance < days_req:
            violations.append("Policy Risk – Insufficient Leave Balance.")
            extra_risk = max(extra_risk, 50)

    adjacent_count = 0
    for ex in (existing_leaves or []):
        es = ex.get("startDate") or ex.get("start_date") or ex.get("from")
        ee = ex.get("endDate") or ex.get("end_date") or ex.get("to")
        if _overlap(leave_start, leave_end, es, ee):
            overlapping_leaves.append(ex)
            extra_risk = max(extra_risk, 100)  # Reject
        elif _adjacent(leave_start, leave_end, es, ee, 1):
            adjacent_count += 1
            if extra_risk < 100:
                extra_risk = max(extra_risk, 25)

    if overlapping_leaves:
        violations.append(
            "Overlapping leave: {} existing request(s) overlap this period. Request blocked.".format(len(overlapping_leaves))
        )
    if adjacent_count > 0:
        violations.append(
            "Adjacent leave: {} request(s) within 1 day of this period. Extended leave pattern.".format(adjacent_count)
        )

    passed = extra_risk < 100 and not any("Insufficient" in v for v in violations)
    return (passed, extra_risk if extra_risk else None, violations, overlapping_leaves)
