# Zoho Creator Table Schema

## Table: Spoke_Activity_Discrepancies

This table stores GPS discrepancy records detected by the validation system.

### Fields

| Field Name | Type | Required | Description |
|------------|------|----------|-------------|
| `Stop_ID` | Single Line | Yes | Spoke stop ID (e.g., `plans/xxx/stops/yyy`) |
| `Plan_ID` | Single Line | Yes | Spoke plan ID |
| `Plan_Title` | Single Line | No | Plan title for reference |
| `Driver_ID` | Single Line | No | Spoke driver ID |
| `Driver_Name` | Single Line | No | Driver display name |
| `Address` | Multi Line | No | Planned stop address |
| `Planned_Latitude` | Decimal | Yes | Geocoded address latitude |
| `Planned_Longitude` | Decimal | Yes | Geocoded address longitude |
| `Actual_Latitude` | Decimal | Yes | GPS latitude at completion |
| `Actual_Longitude` | Decimal | Yes | GPS longitude at completion |
| `Distance_Meters` | Number | Yes | Calculated distance in meters |
| `Tier` | Picklist | Yes | Classification: `normal`, `review`, `escalate` |
| `Attempted_At` | DateTime | No | When stop was marked complete |
| `Delivery_State` | Single Line | No | Spoke delivery state |
| `Flagged_At` | DateTime | Yes | When this record was created |
| `Status` | Picklist | Yes | Review status (see below) |
| `Reviewer_Notes` | Multi Line | No | Notes from reviewer |
| `Reviewed_By` | Single Line | No | Who reviewed this record |
| `Reviewed_At` | DateTime | No | When it was reviewed |

### Status Values

| Status | Description |
|--------|-------------|
| `new` | Newly detected, awaiting review |
| `reviewed` | Has been reviewed, no action needed |
| `dismissed` | False positive, dismissed |
| `escalated` | Escalated for further action |

### Zoho Creator Setup Instructions

1. Create new application: `spoke-activity-validation`
2. Create form with fields above
3. Set up workflow rules:
   - On new record with `Tier = escalate`: Send email to Damione
   - On status change: Log audit trail
4. Create report views:
   - `All_Discrepancies`: All records
   - `Pending_Review`: Where `Status = new`
   - `Escalations`: Where `Tier = escalate`
   - `By_Driver`: Grouped by Driver_Name
