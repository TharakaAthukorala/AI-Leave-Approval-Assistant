# AI Leave Approval Assistant

A **user-friendly, consolidated system** that implements the **AI Leave Approval Assistant** specification for OrangeHRM. It helps managers make risk-aware leave decisions using team capacity, feature timelines, and policy checks.

## Features (consolidated from SRS)

- **From & To date** – Select leave period.
- **Consolidated CSV upload** – Projects & timelines (feature name, start/end, risk level, release date, team, assignees). Optional teams CSV for capacity (team, total members, minimum required).
- **Team capacity evaluation (Story 1)** – Risk score when capacity falls below minimum.
- **Feature timeline & risk impact (Story 2)** – Overlap with active features, high-risk features, release window.
- **Composite risk (Story 3)** – Combined capacity + timeline score; recommendation: Approve / Review / Suggest Alternate.
- **Policy compliance (Story 4)** – Leave balance, overlapping leave, adjacent leave (±1 day).
- **AI leave predictor** – Single action to get risk score, recommendation, explanation, and alternate date suggestions.
- **OrangeHRM Leave API** – Optional integration: `GET /api/v2/leave/employees/leave-requests` with `fromDate` & `toDate`.

## Theme

- **OrangeHRM & green** – Header and accents use green (`#82bc00`, `#5a8500`); cards and UI aligned with a clean, OrangeHRM-style layout.

## Quick start

```bash
cd "/home/administrator/Documents/AI Hackathon/System 2"
python3 -m venv venv
source venv/bin/activate   # or venv\Scripts\activate on Windows
pip install -r requirements.txt
export ORANGEHRM_BASE_URL=https://your-instance.orangehrm.com   # optional
export ORANGEHRM_ACCESS_TOKEN=your_bearer_token                # optional
python3 app.py
```

Open **http://localhost:5000**.

## Usage

1. **From date / To date** – Set the leave period.
2. **Team name, team size, minimum required, approved leaves in window** – Adjust if not using teams CSV.
3. **Upload CSV** – Use `sample_projects.csv` (and optionally `sample_teams.csv`) or your own. Column names are flexible (e.g. feature name, start, end, risk level, release date, team, assigned employees).
4. **OrangeHRM (optional)** – Enter base URL and Bearer token, then “Fetch leave requests” for the selected range.
5. **Predict leave risk** – Runs the full evaluation and shows score, recommendation, explanation, and suggested alternate dates when high risk.

## API (for integration)

- `POST /api/upload/csv` – Upload projects/timelines CSV (form field `file` or `projects_file`).
- `GET /api/orangehrm/leave-requests?fromDate=...&toDate=...` – Proxy to OrangeHRM (header `Authorization: Bearer <token>` or env).
- `POST /api/predict` – Body: `{ "fromDate", "toDate", "teamName?", "totalTeamMembers?", "minimumRequired?", "approvedLeavesInWindow?", "leaveBalance?" }`. Returns risk score, recommendation, explanation, alternate dates.

## OrangeHRM Leave API reference

- [List Leave Requests](https://api.orangehrm.com/#api-Leave_Requests-getLeaveRequests)  
- Base path: `/web/index.php/api/v2/leave/employees/leave-requests`  
- Query: `fromDate`, `toDate`. Auth: Bearer token.

## Spec alignment

| Story | Coverage |
|-------|----------|
| Story 1 – Team capacity | Capacity risk 0/20/40/70; threshold check; explanation. |
| Story 2 – Feature timeline | Overlap +25, high-risk +50, release week +70; explanation. |
| Story 3 – Composite | Average of capacity & timeline; risk level; recommendation; explanation. |
| Story 4 – Policy | Balance, overlapping leave (reject), adjacent leave (±1). |
| Phase 2 | Alternate date suggestion (next 10 working days); release week; risk levels. |

## License

Use in line with your hackathon/organization terms.
