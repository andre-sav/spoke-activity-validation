# Operations Runbook

## Daily Operations

### Scheduled Validation (Automated)

The validation script runs daily at [TBD time] via [TBD scheduler].

**What it does:**
1. Fetches plans from the previous day
2. Validates all completed stops
3. Calculates GPS discrepancies
4. Writes review/escalate tier records to Zoho Creator
5. Sends notification if escalations found

**Expected runtime:** 5-10 minutes for typical daily volume

---

## Manual Operations

### Run Validation Manually

```bash
cd /Users/boss/Projects/spoke-activity-validation
source venv/bin/activate

# Last 7 days
python -m src.main --days 7

# Specific date range
python -m src.main --start 2025-01-01 --end 2025-01-07

# Dry run (no Zoho write)
python -m src.main --dry-run

# Output to file instead of Zoho
python -m src.main --output data/output/report.json
```

### Run API Probe

```bash
python -m src.probe
```

### Run Tests

```bash
pytest tests/ -v
```

---

## Troubleshooting

### Error: "SPOKE_API_KEY is required"

**Cause:** Environment not configured  
**Fix:** 
```bash
cp .env.example .env
# Edit .env with your API key
```

### Error: "Rate limit exceeded" (429)

**Cause:** Too many API requests  
**Fix:** Script has automatic backoff, but if persistent:
- Reduce date range
- Add delay between requests in config
- Contact Spoke to increase limits


### Error: "No attemptedLocation data found"

**Cause:** Stops don't have GPS data recorded  
**Possible reasons:**
- BD has location services disabled
- App version doesn't capture GPS
- Test/demo data

**Fix:** 
- Verify BD phones have location enabled
- Check Spoke app version
- Contact Spoke support

### Error: "Plan is no longer accessible" (403)

**Cause:** Plan is older than your Spoke plan tier allows  
**Fix:**
- Use more recent date range
- Upgrade Spoke plan for longer history

### High False Positive Rate

**Cause:** Thresholds too low  
**Fix:**
1. Review flagged records for patterns
2. Adjust thresholds in config.py
3. Document change in docs/thresholds.md

---

## Monitoring

### Key Metrics

| Metric | Expected | Alert If |
|--------|----------|----------|
| Daily discrepancy rate | < 5% of stops | > 10% |
| Escalation rate | < 1% of stops | > 5% |
| Script runtime | < 10 min | > 30 min |
| API errors | 0 | > 5 per run |

### Log Locations

- Script output: stdout (captured by scheduler)
- Detailed logs: Set `LOG_LEVEL=DEBUG` in .env

---

## Escalation Workflow

### When Escalation Detected

1. Record created in Zoho Creator with `Tier = escalate`
2. Zoho Flow triggers email to Damione
3. Email contains: Driver name, distance, address, timestamp, link to record

### Review Process (Damione)

1. Open Zoho Creator app
2. Navigate to "Pending Review" report
3. For each record:
   - Review location data
   - Check if legitimate (large property, GPS issue, etc.)
   - Update status: `reviewed`, `dismissed`, or `escalated`
   - Add notes if needed
4. If escalated further: Follow HR/operational procedures

---

## Maintenance

### Weekly
- Review any dismissed records for threshold tuning
- Check error logs for patterns

### Monthly
- Review threshold effectiveness
- Update tuning log in docs/thresholds.md
- Archive old records if needed

### As Needed
- Update Spoke API client if API changes
- Adjust thresholds based on data
