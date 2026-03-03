"""Parse consolidated CSV for projects & timelines."""
import csv
import io
from datetime import datetime
from typing import Any, List, Optional, Tuple

def _parse_date(val: Any) -> Optional[str]:
    if val is None or (isinstance(val, str) and not val.strip()):
        return None
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            datetime.strptime(s[:10], fmt)
            return s[:10]
        except Exception:
            continue
    return s[:10] if len(s) >= 10 else s

def parse_projects_timelines_csv(content: bytes) -> Tuple[List[dict], List[str]]:
    """
    Parse CSV with columns for projects/features and timelines.
    Expected columns (flexible names): feature name, start date, end date, risk level,
    release date, team, assigned employees, date flexibility.
    Returns (list of row dicts, list of errors).
    """
    text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    errors = []
    seen = set()
    for i, row in enumerate(reader):
        raw = dict(row)
        # Normalize keys (case-insensitive, strip)
        key_map = {k.strip().lower().replace(" ", "_"): k for k in raw}
        def get(*names):
            for n in names:
                for k, v in key_map.items():
                    if n in k or k in n:
                        return raw.get(v, "").strip() or None
            return None
        name = get("feature", "name", "project", "title") or f"Feature_{i+1}"
        start = _parse_date(get("start", "from", "feature_start", "start_date"))
        end = _parse_date(get("end", "to", "feature_end", "end_date"))
        risk = (get("risk", "feature_risk", "risk_level") or "Low").strip()
        release = _parse_date(get("release", "release_date"))
        team = get("team")
        employees = get("employees", "assigned", "assignees")
        if employees:
            employees = [e.strip() for e in str(employees).replace(";", ",").split(",") if e.strip()]
        else:
            employees = []
        flexibility = (get("flexibility", "date_flexibility") or "Medium").strip()
        rec = {
            "feature_name": name,
            "feature_start": start,
            "feature_end": end,
            "feature_risk_level": risk,
            "release_date": release,
            "team": team,
            "assigned_employees": employees,
            "date_flexibility": flexibility,
        }
        rows.append(rec)
    return (rows, errors)

def parse_teams_capacity_csv(content: Any) -> Tuple[List[dict], List[str]]:
    """
    Parse CSV for team capacity: team name, total members, minimum required, etc.
    """
    text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
    reader = csv.DictReader(io.StringIO(text))
    rows = []
    errors = []
    key_map = None
    for row in reader:
        raw = dict(row)
        key_map = {k.strip().lower().replace(" ", "_"): k for k in raw}
        def get(*names):
            for n in names:
                for k in key_map:
                    if n in k or k in n:
                        return raw.get(key_map[k], "").strip() or None
            return None
        team = get("team", "name") or "Default"
        total = get("total", "members", "total_members")
        try:
            total = int(total) if total else 3
        except ValueError:
            total = 3
        min_req = get("minimum", "min_required", "min_capacity")
        try:
            min_req = int(min_req) if min_req else 1
        except ValueError:
            min_req = 1
        rows.append({"team": team, "total_members": total, "minimum_required": min_req})
    return (rows, errors)
