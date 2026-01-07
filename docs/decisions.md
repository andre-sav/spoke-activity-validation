# Decision Log

Architectural decisions and rationale for the Spoke Activity Validation system.

## Decision 001: Tiered Threshold Approach

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Need to classify GPS discrepancies in a way that balances false positives against missed detections.

### Decision
Use three tiers: Normal (< 250m), Review (250-500m), Escalate (> 500m)

### Rationale
- Single threshold would either catch too many false positives or miss legitimate issues
- Tiered approach allows for analysis of borderline cases
- Thresholds account for GPS error, geocoding variance, and parking situations

### Consequences
- More complex data model (need to store tier)
- Requires different handling for each tier
- Allows tuning without breaking the system

---

## Decision 002: Batch Processing vs Real-Time

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Could implement real-time validation via webhooks or batch processing via scheduled jobs.

### Decision
Start with batch processing (scheduled Python script)

### Rationale
- Simpler to implement and debug
- Webhooks may not include all required data (needs verification)
- No immediate action required on discrepancies (review process is manual)
- Can add real-time later as Phase 2

### Consequences
- Discrepancies detected with delay (up to 24h if daily batch)
- No hosting required initially
- Easier to test and validate

---

## Decision 003: Python + Zoho Creator Architecture

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Need to store and manage discrepancy records with workflow capabilities.

### Decision
- Python script for validation logic and API interaction
- Zoho Creator for data storage, workflow, and UI

### Rationale
- Fits existing technology stack
- Zoho Creator provides UI for review workflow without custom development
- Python offers best libraries for API work and geospatial calculations
- Can schedule via multiple methods (cron, Catalyst, GitHub Actions)

### Consequences
- Two systems to maintain
- Need Zoho Creator API integration
- Strong separation of concerns (processing vs workflow)

---

## Decision 004: Escalation Owner

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Someone needs to review flagged discrepancies and take action.

### Decision
Damione (supervisor) is the primary escalation owner.

### Rationale
- Has authority to take action
- Needs visibility into BD activity

### Consequences
- Need notification workflow to Damione
- Damione needs access to Zoho Creator app

---

## Decision 005: Driver Dropdown Uses 90-Day Lookback

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Driver dropdown in Streamlit app was only showing drivers with activity in the *currently selected date range*. This caused confusion when drivers appeared/disappeared based on filter settings.

### Decision
Populate driver dropdown from all cached activity (90 days), not the date-filtered subset.

### Rationale
- Drivers may not have activity every week but are still valid filter targets
- Consistent dropdown reduces confusion
- 90-day cache ensures historical operatives remain accessible
- Selected driver + date range filter can still show "0 stops" appropriately

### Implementation
- Added `cache.get_active_drivers(since_date)` method
- App calls with `date.today() - timedelta(days=90)`
- Caption shows "X operatives active in last 90 days"

### Consequences
- Dropdown stable regardless of date filter changes
- May show drivers with no recent activity (acceptable)


---

## Decision 006: Operations Control Room UI Aesthetic

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Default Streamlit styling lacks visual hierarchy and professional polish. Needed to apply design principles: Scale, Visual Hierarchy, Balance, Contrast, and Gestalt.

### Decision
Implement custom "Operations Control Room" dark theme with status-driven colors.

### Design Principles Applied

| Principle | Implementation |
|-----------|----------------|
| **Scale** | Escalation metric 2x larger than others |
| **Hierarchy** | Alert banner → KPIs → Charts → Drill-down |
| **Balance** | Intentional column sizing, sidebar anchors layout |
| **Contrast** | Dark background (#0a0a0f) + bright status colors |
| **Gestalt** | Card-based grouping, proximity for related items |

### Color System
- **Normal**: #22c55e (green)
- **Review**: #f59e0b (amber)
- **Escalate**: #ef4444 (red)
- **Background**: #0a0a0f to #1a1a24 gradient

### Typography
- Headers: Plus Jakarta Sans (600-700 weight)
- Data: JetBrains Mono (monospace)

### Consequences
- Custom CSS injection (~200 lines)
- Dark map style (carto-darkmatter)
- More maintainable design system via CSS variables
- Professional appearance suitable for supervisor review


---

## Decision 007: Miles as Display Unit

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Original thresholds set in meters (250m, 500m) but US-based field operatives more familiar with miles.

### Decision
Display all distances in miles while keeping internal storage in meters.

### Conversion
- 250m → 0.16 mi (review threshold)
- 500m → 0.31 mi (escalate threshold)

### Implementation
- Added `meters_to_miles()` helper function
- All UI displays converted
- Database still stores meters (no migration needed)

---

## Decision 008: Minimum 100 Stops for Dropdown

**Date:** 2025-01-06  
**Status:** Accepted

### Context
Dropdown included drivers with minimal activity, cluttering the list.

### Decision
Only show drivers with 100+ total stops in the dropdown.

### Rationale
- Reduces dropdown from 36 to 25 drivers
- Focuses on active operatives worth monitoring
- Low-activity drivers can still be found via "All Operatives" view

### Implementation
- Added `cache.get_drivers_with_min_stops(min_stops)` method
