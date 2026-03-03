"""AI Leave Predictor: composite evaluation and explanation generation."""
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from engines.capacity import capacity_risk_score
from engines.timeline import timeline_risk_score
from engines.composite import composite_risk, get_risk_level, get_recommendation
from engines.policy import policy_checks
from engines.alternates import suggest_alternates

def _parse_dt(s) -> Optional[datetime]:
    if s is None:
        return None
    if isinstance(s, datetime):
        return s
    if hasattr(s, "strip"):
        s = str(s).strip()[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            continue
    return None

def _fmt_date(d: datetime) -> str:
    return d.strftime("%d %b %Y") if d else ""

def _leaves_overlapping_window(
    existing_leaves: List[dict], from_date: str, to_date: str
) -> List[dict]:
    """Return leave records that overlap the given date window."""
    req_start = _parse_dt(from_date)
    req_end = _parse_dt(to_date)
    if not req_start or not req_end:
        return []
    if req_end < req_start:
        req_start, req_end = req_end, req_start
    req_s, req_e = req_start.date(), req_end.date()
    out = []
    for ex in existing_leaves or []:
        es = ex.get("startDate") or ex.get("from")
        ee = ex.get("endDate") or ex.get("to")
        if not es or not ee:
            continue
        try:
            s = _parse_dt(es)
            e = _parse_dt(ee)
            if s and e and not (e.date() < req_s or s.date() > req_e):
                out.append(ex)
        except Exception:
            continue
    return out

def _compute_project_impacts(
    features: List[dict],
    existing_leaves: List[dict],
    from_date: str,
    to_date: str,
) -> List[Dict[str, Any]]:
    """
    For each project/feature overlapping the leave window, compute:
    - assigned employees, who among them is on leave in the window,
    - delivery impact summary, and who to consider asking to cancel leave.
    """
    overlapping_leaves = _leaves_overlapping_window(existing_leaves, from_date, to_date)
    impacts = []
    for f in features or []:
        f_start = _parse_dt(f.get("feature_start") or f.get("start_date"))
        f_end = _parse_dt(f.get("feature_end") or f.get("end_date"))
        if not f_start or not f_end:
            continue
        req_start = _parse_dt(from_date)
        req_end = _parse_dt(to_date)
        if not req_start or not req_end:
            continue
        fs, fe = f_start.date(), f_end.date()
        rs, re = req_start.date(), req_end.date()
        if fe < rs or fs > re:
            continue
        assigned = f.get("assigned_employees") or []
        if not isinstance(assigned, list):
            assigned = [e.strip() for e in str(assigned).replace(";", ",").split(",") if e.strip()]
        assigned_set = {str(a).strip() for a in assigned}
        employees_on_leave = []
        consider_asking_seen = set()
        consider_asking = []
        for lev in overlapping_leaves:
            emp_num = str(lev.get("emp_number") or "").strip()
            emp_id = str(lev.get("emp_id") or "").strip()
            key = emp_num or emp_id
            if not key:
                continue
            in_assigned = emp_num in assigned_set or emp_id in assigned_set
            if not in_assigned or key in consider_asking_seen:
                continue
            consider_asking_seen.add(key)
            display = (
                (lev.get("employeeName") or "").strip()
                or f"{lev.get('firstName') or ''} {lev.get('lastName') or ''}".strip()
                or f"Employee {key}"
            )
            consider_asking.append({
                "emp_id": emp_id or emp_num,
                "emp_number": emp_num or emp_id,
                "display": f"{key} – {display}" if key else display,
            })
            employees_on_leave.append(key)
        total_assigned = len(assigned_set)
        on_leave_count = len(employees_on_leave)
        if total_assigned == 0:
            impact_summary = "No assigned employees in CSV."
        else:
            impact_summary = f"{on_leave_count} of {total_assigned} assigned on leave in this period."
        impacts.append({
            "projectName": f.get("feature_name") or f.get("name") or "Unnamed",
            "team": f.get("team") or "—",
            "releaseDate": f.get("release_date"),
            "featureRiskLevel": (f.get("feature_risk_level") or f.get("risk_level") or "Low").strip(),
            "assignedEmployees": list(assigned_set),
            "onLeaveCount": on_leave_count,
            "impactSummary": impact_summary,
            "considerAskingToCancel": consider_asking,
        })
    return impacts

def evaluate_leave(
    from_date: str,
    to_date: str,
    team_name: str = "Default",
    total_team_members: int = 3,
    minimum_required: int = 1,
    approved_leaves_in_window: int = 0,
    features: Optional[List[dict]] = None,
    release_date: Optional[str] = None,
    leave_balance: Optional[float] = None,
    existing_leaves: Optional[List[dict]] = None,
    employee_id: Optional[str] = None,
    release_window_days: int = 5,
) -> Dict[str, Any]:
    """
    Run full evaluation: policy -> capacity -> timeline -> composite -> explanation.
    Returns dict with score, riskLevel, recommendation, explanation, alternateDates, policyViolations.
    """
    req_start = _parse_dt(from_date)
    req_end = _parse_dt(to_date)
    if not req_start or not req_end:
        return {
            "success": False,
            "error": "Invalid from_date or to_date",
            "riskLevel": None,
            "recommendation": None,
            "explanation": None,
            "projectImpacts": [],
        }
    if req_end < req_start:
        req_end, req_start = req_start, req_end

    # Per-project impact: overlapping projects, who is on leave, who to ask to cancel
    project_impacts = _compute_project_impacts(
        features or [], existing_leaves or [], from_date, to_date
    )

    # Policy checks
    required_days = (req_end - req_start).days + 1
    policy_ok, policy_risk, policy_violations, overlapping_leaves = policy_checks(
        from_date, to_date,
        leave_balance, required_days,
        existing_leaves or [],
    )
    policy_violations_dedup = list(dict.fromkeys(policy_violations)) if policy_violations else []
    if not policy_ok and policy_violations and any("Insufficient" in v for v in policy_violations):
        return {
            "success": True,
            "capacityScore": None,
            "timelineScore": None,
            "finalScore": policy_risk or 50,
            "riskLevel": "High",
            "recommendation": "Reject",
            "explanation": " ".join(policy_violations_dedup),
            "alternateDates": [],
            "policyViolations": policy_violations_dedup,
            "overlappingLeaves": [],
            "projectImpacts": project_impacts,
        }
    if policy_violations and any("Overlapping" in v for v in policy_violations):
        def _emp_display(o: dict) -> str:
            n = o.get("employeeName")
            if n and str(n).strip() and str(n).strip() != "—":
                return str(n).strip()
            first = str(o.get("firstName") or "").strip()
            last = str(o.get("lastName") or "").strip()
            if first or last:
                return (first + " " + last).strip()
            emp_num = o.get("emp_number") or o.get("emp_id")
            if emp_num is not None:
                return "Employee " + str(emp_num)
            return "—"

        def _days_display(o: dict):
            amt = o.get("leave_amount")
            if amt is not None and str(amt).strip():
                return str(amt).strip()
            from datetime import datetime
            try:
                f, t = o.get("from"), o.get("to")
                if f and t:
                    s = datetime.strptime(str(f)[:10], "%Y-%m-%d").date()
                    e = datetime.strptime(str(t)[:10], "%Y-%m-%d").date()
                    return str((e - s).days + 1)
            except Exception:
                pass
            return None

        overlap_for_api = []
        for o in overlapping_leaves:
            emp_id = o.get("emp_id") or o.get("emp_number")
            emp_name = _emp_display(o)
            if emp_id is not None and str(emp_id).strip() and emp_name != "—":
                employee_display = str(emp_id).strip() + " – " + emp_name
            elif emp_id is not None and str(emp_id).strip():
                employee_display = str(emp_id).strip() + " – " + (emp_name or "Employee " + str(emp_id))
            else:
                employee_display = emp_name
            overlap_for_api.append({
                "employee": employee_display,
                "employeeName": emp_name,
                "emp_id": o.get("emp_id"),
                "emp_number": o.get("emp_number"),
                "from": o.get("from"),
                "to": o.get("to"),
                "leave_type_name": o.get("leave_type_name") or "—",
                "id": o.get("id"),
                "leave_request_id": o.get("leave_request_id"),
                "leave_amount": _days_display(o) or o.get("leave_amount"),
                "comments": o.get("comments"),
            })
        return {
            "success": True,
            "capacityScore": None,
            "timelineScore": None,
            "finalScore": 100,
            "riskLevel": "High",
            "recommendation": "Reject",
            "explanation": " ".join(policy_violations_dedup),
            "alternateDates": [],
            "policyViolations": policy_violations_dedup,
            "overlappingLeaves": overlap_for_api,
            "projectImpacts": project_impacts,
        }

    # Capacity score
    cap_score = capacity_risk_score(
        total_team_members,
        approved_leaves_in_window,
        1,  # new leave count
        minimum_required,
    )
    if cap_score is None:
        cap_score = 0

    # Timeline score
    timeline_val, overlap_feature, timeline_reason = timeline_risk_score(
        req_start, req_end,
        features or [],
        _parse_dt(release_date) if release_date else None,
        release_window_days,
    )
    if timeline_val is None:
        timeline_val = 0

    # Apply policy extra risk
    if policy_risk:
        cap_score = min(100, (cap_score or 0) + policy_risk)
        timeline_val = min(100, (timeline_val or 0) + policy_risk)

    # Composite
    final_score, risk_level, recommendation = composite_risk(cap_score, timeline_val)
    if final_score is None:
        return {
            "success": True,
            "capacityScore": cap_score,
            "timelineScore": timeline_val,
            "finalScore": None,
            "riskLevel": None,
            "recommendation": "Could not produce a recommendation.",
            "explanation": "Insufficient data for capacity and timeline evaluation.",
            "alternateDates": [],
            "policyViolations": policy_violations_dedup,
            "overlappingLeaves": [],
            "projectImpacts": project_impacts,
        }

    # Build explanation
    date_range_str = f"{_fmt_date(req_start)} – {_fmt_date(req_end)}"
    if risk_level == "Low":
        expl = (
            f"Low Risk\n"
            f"Approving leave for {date_range_str} maintains sufficient {team_name} team capacity. "
        )
        if not overlap_feature:
            expl += "No overlap with critical feature timelines detected. Safe to approve."
        else:
            expl += "Safe to approve."
    elif risk_level == "Medium":
        expl = (
            f"Medium Risk\n"
            f"Approving leave for {date_range_str} "
        )
        if cap_score and cap_score >= 40:
            expl += f"reduces the {team_name} team capacity to the minimum threshold. "
        if overlap_feature:
            expl += f"The leave overlaps with the active feature \"{overlap_feature}\". "
        expl += "Manager review recommended."
    else:
        expl = (
            f"High Risk\n"
            f"Approving leave for {date_range_str} "
        )
        if cap_score and cap_score >= 70:
            expl += f"will reduce the {team_name} team below minimum capacity. "
        if overlap_feature:
            expl += f"The leave overlaps with the high-risk feature \"{overlap_feature}\". "
        expl += "Suggested alternative dates below."

    # Alternate dates for High Risk
    alternate_dates = []
    if risk_level == "High" and final_score is not None:
        def risk_calc(alt_start, alt_end):
            cap = capacity_risk_score(
                total_team_members, approved_leaves_in_window, 1, minimum_required
            )
            tl, _, _ = timeline_risk_score(
                alt_start, alt_end, features or [],
                _parse_dt(release_date) if release_date else None, release_window_days
            )
            c, _, _ = composite_risk(cap or 0, tl or 0)
            return c or 100
        alts = suggest_alternates(req_start, req_end, 10, risk_calc)
        for alt_start, alt_end, score in alts:
            if score is not None and score < final_score:
                alternate_dates.append({
                    "from": alt_start.strftime("%Y-%m-%d"),
                    "to": alt_end.strftime("%Y-%m-%d"),
                    "score": round(score, 1),
                })
        if not alternate_dates:
            expl += f"\nNo lower-risk alternative dates were found; manager review required. ({int(final_score)}/100)"

    return {
        "success": True,
        "capacityScore": cap_score,
        "timelineScore": timeline_val,
        "finalScore": round(final_score, 1),
        "riskLevel": risk_level,
        "recommendation": recommendation,
        "explanation": expl,
        "alternateDates": alternate_dates[:3],
        "overlappingFeature": overlap_feature,
        "policyViolations": policy_violations_dedup,
        "overlappingLeaves": [],
        "projectImpacts": project_impacts,
    }
