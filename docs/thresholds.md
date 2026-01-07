# Threshold Configuration

## Current Thresholds

| Tier | Distance | Action |
|------|----------|--------|
| **Normal** | < 250m | No flag |
| **Review** | 250m – 500m | Log for analysis |
| **Escalate** | > 500m | Flag for immediate review |

## Rationale

### GPS Accuracy Factors

GPS accuracy varies based on multiple factors:

| Scenario | Typical Error |
|----------|---------------|
| Open outdoor, good signal | 3–10m |
| Urban area, moderate signal | 10–30m |
| Urban canyon (tall buildings) | 30–100m |
| Indoor / parking structure | 50–200m |

### Address Geocoding Variance

Spoke geocodes addresses, which introduces additional variance:
- Rural addresses: Can be off by 100m+
- Large complexes (malls, campuses): Centroid may be far from actual entrance
- New construction: Address may not be in geocoding database

### Combined Tolerance

The 250m threshold accounts for:
- Maximum expected GPS error (~100m worst case)
- Maximum expected geocoding error (~100m)
- Buffer for legitimate parking situations (~50m)

The 500m threshold indicates:
- Very likely NOT at the location
- Would require deliberate action to be this far off
- Warrants immediate investigation

## Tuning Log

| Date | Change | Reason | Result |
|------|--------|--------|--------|
| 2025-01-06 | Initial: 250m/500m | Baseline based on GPS/geocoding analysis | Pending data |
| | | | |

## Adjustment Process

1. Run validation for 2 weeks with current thresholds
2. Review false positive rate (legitimate stops flagged)
3. Review false negative rate (if suspicious activity discovered retroactively)
4. Adjust thresholds based on data
5. Document changes in tuning log
