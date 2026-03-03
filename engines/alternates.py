"""Alternate date suggestion for High Risk - next 10 working days."""
from datetime import datetime, timedelta
from typing import Callable, List, Optional, Tuple

def _wd_after(d: datetime, n: int) -> datetime:
    """N working days after d."""
    count = 0
    current = d.date()
    while count < n:
        current += timedelta(days=1)
        if current.weekday() < 5:
            count += 1
    from datetime import time
    return datetime.combine(current, time.min)

def suggest_alternates(
    from_date: datetime,
    to_date: datetime,
    max_working_days_ahead: int = 10,
    risk_calculator: Optional[Callable[[datetime, datetime], float]] = None,
) -> List[Tuple[datetime, datetime, Optional[float]]]:
    """
    Propose alternate ranges (start, end, risk_score) within the next working days.
    If risk_calculator is provided, returns (start, end, score); else (start, end, None).
    """
    from_d = from_date.date()
    to_d = to_date.date()
    span_days = (to_d - from_d).days + 1
    wd_span = 0
    d = from_d
    while wd_span < span_days and d <= to_d + timedelta(days=14):
        if d.weekday() < 5:
            wd_span += 1
        d += timedelta(days=1)
    working_days_in_span = wd_span

    results = []
    start = from_date
    for i in range(1, min(max_working_days_ahead + 1, 11)):
        alt_start = _wd_after(to_date, i)
        alt_end = _wd_after(alt_start, max(0, working_days_in_span - 1))
        score = None
        if risk_calculator:
            try:
                score = risk_calculator(alt_start, alt_end)
            except Exception:
                pass
        results.append((alt_start, alt_end, score))
    return results[: 5]  # Return up to 5 alternatives
