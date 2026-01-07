# Spoke Activity Validation

GPS discrepancy detection system for Business Developer (BD) field activity verification using the Spoke (Circuit) API.

## Purpose

Validates that BDs are physically present at locations when marking stops as complete in the Spoke mobile app by comparing:
- **Planned location**: Geocoded address of the stop
- **Actual location**: GPS coordinates recorded at completion time

## Threshold Tiers

| Tier | Distance | Action |
|------|----------|--------|
| Normal | < 250m | No flag |
| Review | 250m – 500m | Log for analysis |
| Escalate | > 500m | Flag for immediate review |

## Quick Start

```bash
# 1. Clone/navigate to project
cd /Users/boss/Projects/spoke-activity-validation

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure credentials
cp .env.example .env
# Edit .env with your Spoke API key

# 5. Run probe to verify API access
python -m src.probe

# 6. Run validation
python -m src.main --days 7
```

## Project Structure

```
spoke-activity-validation/
├── README.md                    # This file
├── requirements.txt             # Python dependencies
├── .env.example                 # Template for credentials
├── .env                         # Actual credentials (gitignored)
├── .gitignore                   # Git ignore rules
├── config.py                    # Thresholds, API config, constants
├── src/
│   ├── __init__.py
│   ├── spoke_client.py          # Spoke API wrapper
│   ├── geo_utils.py             # Haversine distance calculation
│   ├── validator.py             # Core validation logic
│   ├── probe.py                 # API verification script
│   └── main.py                  # CLI entry point
├── tests/
│   ├── __init__.py
│   ├── test_geo_utils.py        # Distance calculation tests
│   └── test_validator.py        # Validation logic tests
├── data/
│   ├── sample_stops.json        # Mock data for testing
│   └── output/                  # Generated reports
└── docs/
    ├── schema.md                # Table schema
    ├── thresholds.md            # Threshold rationale
    ├── decisions.md             # Decision log
    └── runbook.md               # Operations guide
```

## Configuration

### Environment Variables (.env)

```
SPOKE_API_KEY=your_api_key_here
SPOKE_BASE_URL=https://api.getcircuit.com/public/v0.2b

ZOHO_CLIENT_ID=your_zoho_client_id
ZOHO_CLIENT_SECRET=your_zoho_client_secret
ZOHO_REFRESH_TOKEN=your_zoho_refresh_token
ZOHO_CREATOR_APP=your_app_link_name
ZOHO_CREATOR_REPORT=Spoke_Activity_Discrepancies
```

### Thresholds (config.py)

```python
THRESHOLD_REVIEW_METERS = 250    # Flag for review
THRESHOLD_ESCALATE_METERS = 500  # Flag for immediate review
```

## Usage

### Probe (verify API connectivity)
```bash
python -m src.probe
```

### Validate recent activity
```bash
# Last 7 days (default)
python -m src.main

# Custom date range
python -m src.main --start 2025-01-01 --end 2025-01-06

# Specific plan
python -m src.main --plan-id abc123

# Output to file
python -m src.main --output data/output/report.json
```

### Run tests
```bash
pytest tests/ -v
```

## Escalation Workflow

1. Script runs daily (scheduled via cron/Catalyst)
2. Discrepancies written to SQLite table
3. Zoho Flow triggers on new "Escalate" tier records
4. Notification sent to Damione for review
5. Damione updates status: reviewed / dismissed / escalated

## Owner

- **Project**: Andres
- **Review escalation**: Damione

## Decision Log

See [docs/decisions.md](docs/decisions.md) for architectural decisions and rationale.
