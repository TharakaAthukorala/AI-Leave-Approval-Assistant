"""Main and API routes."""
import os
from flask import Blueprint, send_from_directory, request, jsonify, current_app
from datetime import datetime
from services.csv_parser import parse_projects_timelines_csv, parse_teams_capacity_csv
from services.orangehrm import get_leave_requests, normalize_leave_requests, count_overlapping_in_window
from services.predictor import evaluate_leave

main_bp = Blueprint("main", __name__)
api_bp = Blueprint("api", __name__)

# In-memory store for uploaded CSV data (per session / app lifecycle)
_projects_data = []
_teams_data = []

@main_bp.route("/")
def index():
    return send_from_directory(current_app.static_folder, "index.html")

@main_bp.route("/<path:path>")
def static_files(path):
    return send_from_directory(current_app.static_folder, path)

# ---------- API ----------

@api_bp.route("/health")
def health():
    return jsonify({"status": "ok", "service": "AI Leave Approval Assistant"})

@api_bp.route("/config", methods=["GET"])
def get_config():
    return jsonify({
        "orangehrmBaseUrl": current_app.config.get("ORANGEHRM_BASE_URL", ""),
        "releaseWindowDays": current_app.config.get("RELEASE_WINDOW_DAYS", 5),
    })

@api_bp.route("/upload/csv", methods=["POST"])
def upload_csv():
    """Upload consolidated CSV for projects & timelines (and optionally teams)."""
    global _projects_data, _teams_data
    if "file" not in request.files and "projects_file" not in request.files:
        return jsonify({"error": "No file part"}), 400
    file = request.files.get("file") or request.files.get("projects_file")
    if not file or file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    if not file.filename.lower().endswith(".csv"):
        return jsonify({"error": "File must be CSV"}), 400
    try:
        content = file.read()
        # Try projects/timelines format first
        rows, errs = parse_projects_timelines_csv(content)
        if rows:
            _projects_data = rows
        # If single file might contain both, check for team columns
        if "team" in (rows[0] if rows else {}):
            pass  # already in projects
        # Optional second file for teams
        team_file = request.files.get("teams_file")
        if team_file and team_file.filename:
            team_content = team_file.read()
            team_rows, _ = parse_teams_capacity_csv(team_content)
            if team_rows:
                _teams_data = team_rows
        return jsonify({
            "success": True,
            "projectsCount": len(_projects_data),
            "teamsCount": len(_teams_data),
            "errors": errs,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@api_bp.route("/orangehrm/leave-requests", methods=["GET"])
def orangehrm_leave_requests():
    """Proxy to OrangeHRM Leave API. Query params: fromDate, toDate, baseUrl (optional). Header: Authorization Bearer <token>."""
    from_date = request.args.get("fromDate")
    to_date = request.args.get("toDate")
    base_url = (request.args.get("baseUrl") or request.args.get("url") or "").strip()
    if not base_url:
        base_url = current_app.config.get("ORANGEHRM_BASE_URL", "")
    if not base_url:
        return jsonify({"error": "OrangeHRM base URL required. Enter it in the Base URL field or set ORANGEHRM_BASE_URL."}), 400
    token = request.headers.get("Authorization", "").replace("Bearer ", "").strip() or current_app.config.get("ORANGEHRM_ACCESS_TOKEN")
    if not token:
        return jsonify({"error": "OrangeHRM access token required. Enter it in the Access token field or set ORANGEHRM_ACCESS_TOKEN."}), 401
    result, err = get_leave_requests(base_url, token, from_date, to_date)
    if err:
        return jsonify({"error": err, "data": []}), 502
    # result is {"items": list, "raw": full OrangeHRM response}
    items = result.get("items", []) if isinstance(result, dict) else (result or [])
    raw = result.get("raw") if isinstance(result, dict) else None
    return jsonify({"data": items, "raw": raw})

@api_bp.route("/predict", methods=["POST"])
def predict():
    """
    AI Leave Predictor for the given from_date and to_date.
    Body: { fromDate, toDate, teamName?, totalTeamMembers?, minimumRequired?, approvedLeavesInWindow?,
            employeeId?, leaveBalance?, useOrangeHRM?: false }
    Uses uploaded CSV for features; optionally OrangeHRM for existing leaves.
    """
    global _projects_data, _teams_data
    body = request.get_json() or {}
    from_date = body.get("fromDate") or body.get("from_date")
    to_date = body.get("toDate") or body.get("to_date")
    if not from_date or not to_date:
        return jsonify({"success": False, "error": "fromDate and toDate are required"}), 400
    team_name = body.get("teamName") or body.get("team_name") or "Default"
    total_team = int(body.get("totalTeamMembers", body.get("total_team_members", 3)))
    min_req = int(body.get("minimumRequired", body.get("minimum_required", 1)))
    approved_in_window = int(body.get("approvedLeavesInWindow", body.get("approved_leaves_in_window", 0)))
    employee_id = body.get("employeeId") or body.get("employee_id")
    leave_balance = body.get("leaveBalance", body.get("leave_balance"))
    use_orangehrm = body.get("useOrangeHRM", False)
    existing_leaves = body.get("existingLeaves", [])
    if existing_leaves and isinstance(existing_leaves, list) and len(existing_leaves) > 0 and isinstance(existing_leaves[0], dict):
        first = existing_leaves[0]
        if first.get("leave", {}).get("dateRange") or (isinstance(first.get("data"), dict) and "Leave" in (first.get("data") or {})):
            existing_leaves = normalize_leave_requests(existing_leaves)
        # Derive approved_leaves_in_window from OrangeHRM leave API data
        approved_in_window = count_overlapping_in_window(existing_leaves, from_date, to_date)
    release_date = body.get("releaseDate") or body.get("release_date")

    # Resolve team config from uploaded teams CSV
    for t in _teams_data:
        if (t.get("team") or "").strip().lower() == team_name.strip().lower():
            total_team = t.get("total_members", total_team)
            min_req = t.get("minimum_required", min_req)
            break

    # Features for this employee or all
    features = []
    for f in _projects_data:
        assignees = f.get("assigned_employees") or []
        if not assignees or (employee_id and str(employee_id) in [str(a) for a in assignees]):
            features.append(f)
        if employee_id and not assignees:
            features.append(f)  # unassigned = all
    if not features and _projects_data:
        features = _projects_data[:5]  # fallback: use first 5

    # Release date from first high-risk feature if not provided
    if not release_date and features:
        for f in features:
            if (f.get("feature_risk_level") or "").lower() == "high" and f.get("release_date"):
                release_date = f.get("release_date")
                break

    result = evaluate_leave(
        from_date=from_date,
        to_date=to_date,
        team_name=team_name,
        total_team_members=total_team,
        minimum_required=min_req,
        approved_leaves_in_window=approved_in_window,
        features=features,
        release_date=release_date,
        leave_balance=leave_balance,
        existing_leaves=existing_leaves or [],
        employee_id=employee_id,
        release_window_days=current_app.config.get("RELEASE_WINDOW_DAYS", 5),
    )
    return jsonify(result)

@api_bp.route("/data/projects", methods=["GET"])
def get_projects_data():
    """Return currently loaded projects/features from CSV."""
    return jsonify({"data": _projects_data})

@api_bp.route("/data/teams", methods=["GET"])
def get_teams_data():
    """Return currently loaded teams/capacity from CSV."""
    return jsonify({"data": _teams_data})
