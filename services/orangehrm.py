"""OrangeHRM Leave API client.

Leave API response shape (exact):
  {
    "data": [
      {
        "data": {
          "Employee": { "empNumber", "firstName", "lastName", "middleName", "termination_id" },
          "Leave": [ { "date", "leave_request_id", "status", "length_days", ... } ],
          "LeaveRequestComment": [...],
          "LeaveType": { "id", "name", "deleted", "hour_based" },
          "leave_start_date": "YYYY-MM-DD",
          "leave_type_id", "emp_id", "emp_number", "id", "comments", ...
        },
        "id": "2762",
        "leave": {
          "dateRange": { "from": "YYYY-MM-DD", "to": "YYYY-MM-DD", "halfDay": false },
          "leaveAmount", "breakdown", "allowedActions", ...
        }
      }
    ]
  }
"""
import requests
from typing import Any, Dict, List, Optional, Tuple


def normalize_leave_requests(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Convert OrangeHRM leave API items to a flat shape for predictor/policy.
    Compatible with response: top-level data[] where each item has .data, .id, .leave.dateRange.
    Output: list of { from, to, startDate, endDate, emp_number, id, ... } for policy/predictor.
    """
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        # Support both: item.data + item.leave (nested) and flat item with top-level keys
        inner = item.get("data") if isinstance(item.get("data"), dict) else {}
        leave_info = item.get("leave") if isinstance(item.get("leave"), dict) else {}
        date_range = (leave_info.get("dateRange") or {}) if isinstance(leave_info, dict) else {}
        from_dt = (
            date_range.get("from")
            or inner.get("leave_start_date")
            or item.get("from")
            or item.get("leave_start_date")
        )
        to_dt = date_range.get("to") or inner.get("leave_end_date") or item.get("to") or item.get("leave_end_date")
        leave_days = inner.get("Leave") if isinstance(inner.get("Leave"), list) else []
        if not to_dt and leave_days:
            dates = [d.get("date") for d in leave_days if isinstance(d, dict) and d.get("date")]
            if dates:
                to_dt = max(dates)
        if not to_dt and from_dt:
            to_dt = from_dt
        if not from_dt:
            continue
        if not to_dt:
            to_dt = from_dt
        # Employee: nested data.Employee / data.employee or top-level
        employee = (
            inner.get("Employee")
            or inner.get("employee")
            or {}
        )
        if not isinstance(employee, dict):
            employee = {}
        emp = (
            inner.get("emp_number")
            or inner.get("emp_id")
            or employee.get("empNumber")
            or item.get("emp_number")
            or item.get("emp_id")
        )
        first_name = (
            employee.get("firstName")
            or inner.get("firstName")
            or item.get("firstName")
            or ""
        )
        last_name = (
            employee.get("lastName")
            or inner.get("lastName")
            or item.get("lastName")
            or ""
        )
        emp_id = inner.get("emp_id") or item.get("emp_id")
        employee_name = (
            (first_name + " " + last_name).strip()
            or inner.get("employeeName")
            or item.get("employeeName")
            or inner.get("emp_id")
            or item.get("emp_id")
            or str(emp)
            or "—"
        )
        # Leave type: nested data.LeaveType / data.leaveType.name or top-level
        leave_type = (
            inner.get("LeaveType")
            or inner.get("leaveType")
            or {}
        )
        if not isinstance(leave_type, dict):
            leave_type = {}
        lt_top = item.get("leaveType") if isinstance(item.get("leaveType"), dict) else {}
        lt_in_leave = leave_info.get("leaveType") or leave_info.get("leave_type") if isinstance(leave_info, dict) else None
        leave_type_name = (
            (leave_type.get("name") if leave_type else None)
            or (lt_top.get("name") if lt_top else None)
            or (lt_in_leave.get("name") if isinstance(lt_in_leave, dict) and lt_in_leave.get("name") else None)
            or (lt_in_leave if isinstance(lt_in_leave, str) else None)
            or inner.get("leave_type_name")
            or item.get("leave_type_name")
        )
        leave_amount = None
        if isinstance(leave_info, dict):
            leave_amount = leave_info.get("leaveAmount") or leave_info.get("leave_amount")
        leave_amount = leave_amount or item.get("leave_amount") or item.get("leaveAmount")
        if leave_amount is None and leave_days:
            try:
                total = sum(float(d.get("length_days") or 0) for d in leave_days if isinstance(d, dict))
                if total > 0:
                    leave_amount = str(round(total, 2))
            except (TypeError, ValueError):
                pass
        if leave_amount is None and from_dt and to_dt:
            try:
                from datetime import datetime
                s = datetime.strptime(str(from_dt)[:10], "%Y-%m-%d").date()
                e = datetime.strptime(str(to_dt)[:10], "%Y-%m-%d").date()
                leave_amount = str((e - s).days + 1)
            except Exception:
                pass
        out.append({
            "from": from_dt,
            "to": to_dt,
            "startDate": from_dt,
            "endDate": to_dt,
            "emp_number": str(emp) if emp is not None else None,
            "emp_id": emp_id,
            "firstName": first_name,
            "lastName": last_name,
            "employeeName": employee_name,
            "id": item.get("id") or inner.get("id"),
            "leave_request_id": inner.get("id") or item.get("id"),
            "leave_type_id": inner.get("leave_type_id") or item.get("leave_type_id"),
            "leave_type_name": leave_type_name,
            "status": leave_days[0].get("status") if leave_days else None,
            "leave_amount": leave_amount,
            "comments": inner.get("comments") or item.get("comments"),
        })
    return out


def count_overlapping_in_window(
    existing_leaves: List[Dict[str, Any]], from_date: str, to_date: str
) -> int:
    """Count distinct leave requests that overlap the given date window. Uses normalized from/to."""
    from datetime import datetime
    try:
        req_start = datetime.strptime(str(from_date).strip()[:10], "%Y-%m-%d").date()
        req_end = datetime.strptime(str(to_date).strip()[:10], "%Y-%m-%d").date()
    except Exception:
        return 0
    count = 0
    for ex in existing_leaves or []:
        es = ex.get("startDate") or ex.get("start_date") or ex.get("from")
        ee = ex.get("endDate") or ex.get("end_date") or ex.get("to")
        if not es or not ee:
            continue
        try:
            s = datetime.strptime(str(es).strip()[:10], "%Y-%m-%d").date()
            e = datetime.strptime(str(ee).strip()[:10], "%Y-%m-%d").date()
            if not (e < req_start or s > req_end):
                count += 1
        except Exception:
            continue
    return count


# Query string order and format matching Postman (filter[status][] repeated per value)
def _build_leave_requests_query(from_date: str, to_date: str) -> str:
    from_date = from_date or "2026-01-01"
    to_date = to_date or "2027-12-31"
    parts = [
        "filter[attachmentStatus]=",
        "filter[employmentStatus]=",
        "filter[from]=" + from_date,
        "filter[includeAttachmentConfiguration]=true",
        "filter[includeEmployee]=true",
        "filter[includeLeaveType]=true",
        "filter[includeOverdrawn]=0",
        "filter[jobCategory]=",
        "filter[leaveTypeId]=",
        "filter[locations]=",
        "filter[onlyShowMySubordinates]=false",
        "filter[page]=1",
        "filter[pageSize]=50",
        "filter[sortOrder]=ASC",
        "filter[status][]=0",
        "filter[status][]=1",
        "filter[status][]=2",
        "filter[status][]=3",
        "filter[status][]=-1",
        "filter[subUnitId]=",
        "filter[to]=" + to_date,
        "filter[withTerminated]=false",
        "filter[workSchedule]=",
    ]
    return "&".join(parts)


def get_leave_requests(
    base_url: str,
    access_token: str,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
) -> Tuple[Any, Optional[str]]:
    """
    GET leave requests from OrangeHRM API.
    Uses /api/leave/requests with filter[from] and filter[to] (user inputs).
    Returns ({"items": list, "raw": response}, error message if any).
    """
    base = base_url.rstrip("/")
    if "/api/leave/requests" in base:
        full_url = base.split("?")[0]
    else:
        full_url = base + "/api/leave/requests"

    qs = _build_leave_requests_query(from_date, to_date)
    url = full_url + "?" + qs

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        r = requests.get(url, headers=headers, timeout=30)
        r.raise_for_status()
        data = r.json()

        # Extract leave requests array from response (API returns { "data": [ {...}, {...} ] })
        def extract_list(obj):
            if obj is None:
                return []
            if isinstance(obj, list):
                return obj
            if isinstance(obj, dict):
                inner = obj.get("data")
                if isinstance(inner, list):
                    return inner
                if isinstance(inner, dict) and "data" in inner and isinstance(inner["data"], list):
                    return inner["data"]
                if isinstance(obj.get("list"), list):
                    return obj["list"]
                for key in ("body", "result", "entities", "leaves"):
                    val = obj.get(key)
                    if isinstance(val, list):
                        return val
                    if isinstance(val, dict) and isinstance(val.get("data"), list):
                        return val["data"]
            return []

        raw_items = extract_list(data)
        # Normalize for predictor/policy (from, to, startDate, endDate, emp_number, id)
        items = normalize_leave_requests(raw_items)
        return ({"items": items, "raw": data}, None)
    except requests.RequestException as e:
        return (None, str(e))
    except Exception as e:
        return (None, str(e))
