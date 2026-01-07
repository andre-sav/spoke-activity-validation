"""
Spoke Activity Validation - CLI Entry Point

Main script for running validation and outputting results.

Usage:
    python -m src.main --help
    python -m src.main --days 7
    python -m src.main --start 2025-01-01 --end 2025-01-07
    python -m src.main --output data/output/report.json
"""

import sys
import json
import logging
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import click

import config
from src.validator import ActivityValidator
from src.zoho_client import ZohoClient

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger(__name__)


@click.command()
@click.option(
    "--days", 
    default=7, 
    help="Number of days to look back (default: 7)"
)
@click.option(
    "--start", 
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="Start date (YYYY-MM-DD)"
)
@click.option(
    "--end", 
    type=click.DateTime(formats=["%Y-%m-%d"]),
    help="End date (YYYY-MM-DD)"
)
@click.option(
    "--plan-id",
    help="Validate specific plan ID only"
)
@click.option(
    "--output", 
    type=click.Path(),
    help="Output file path (JSON). If not specified, sends to Zoho."
)
@click.option(
    "--include-normal",
    is_flag=True,
    help="Include 'normal' tier (< 250m) in output"
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Validate but don't write to Zoho"
)
def main(
    days: int,
    start: Optional[click.DateTime],
    end: Optional[click.DateTime],
    plan_id: Optional[str],
    output: Optional[str],
    include_normal: bool,
    dry_run: bool
):
    """
    Validate BD field activity by comparing GPS coordinates.
    
    Detects discrepancies between planned stop locations and actual
    GPS coordinates recorded when marking stops complete.
    """
    print("\n" + "=" * 60)
    print("SPOKE ACTIVITY VALIDATION")
    print("=" * 60 + "\n")

    # Determine date range
    if start:
        start_date = start.date()
    else:
        start_date = date.today() - timedelta(days=days)
    
    if end:
        end_date = end.date()
    else:
        end_date = date.today()
    
    print(f"Configuration:")
    print(f"  Date range: {start_date} to {end_date}")
    print(f"  Review threshold: {config.THRESHOLD_REVIEW_METERS}m")
    print(f"  Escalate threshold: {config.THRESHOLD_ESCALATE_METERS}m")
    print(f"  Include normal: {include_normal}")
    print(f"  Output: {output or 'Zoho Creator'}")
    print(f"  Dry run: {dry_run}")
    print()
    
    # Validate configuration
    try:
        config.validate_config()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        print(f"\n❌ {e}")
        print("Please configure your .env file. See .env.example for reference.")
        sys.exit(1)
    
    # Initialize validator
    validator = ActivityValidator()
    
    # Collect discrepancies
    discrepancies = []
    
    if plan_id:
        # Validate single plan
        logger.info(f"Validating single plan: {plan_id}")
        results = validator.validate_plan(plan_id)
        for d in results:
            if include_normal or d.tier != "normal":
                discrepancies.append(d.to_dict())
    else:
        # Validate date range
        for d in validator.validate_date_range(start_date, end_date, include_normal):
            discrepancies.append(d.to_dict())
    
    # Summary
    print("\n" + "-" * 60)
    print("RESULTS SUMMARY")
    print("-" * 60)
    
    tier_counts = {"normal": 0, "review": 0, "escalate": 0}
    for d in discrepancies:
        tier_counts[d["tier"]] += 1
    
    print(f"Total discrepancies found: {len(discrepancies)}")
    print(f"  Normal (< {config.THRESHOLD_REVIEW_METERS}m): {tier_counts.get('normal', 0)}")
    print(f"  Review ({config.THRESHOLD_REVIEW_METERS}-{config.THRESHOLD_ESCALATE_METERS}m): {tier_counts.get('review', 0)}")
    print(f"  Escalate (> {config.THRESHOLD_ESCALATE_METERS}m): {tier_counts.get('escalate', 0)}")

    # Filter to actionable items for output
    actionable = [d for d in discrepancies if d["tier"] in ("review", "escalate")]
    
    if not actionable:
        print("\n✅ No discrepancies requiring review found!")
        sys.exit(0)
    
    # Output handling
    if output:
        # Write to JSON file
        output_path = Path(output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, "w") as f:
            json.dump({
                "generated_at": date.today().isoformat(),
                "date_range": {"start": str(start_date), "end": str(end_date)},
                "thresholds": {
                    "review": config.THRESHOLD_REVIEW_METERS,
                    "escalate": config.THRESHOLD_ESCALATE_METERS
                },
                "summary": tier_counts,
                "discrepancies": actionable
            }, f, indent=2)
        
        print(f"\n✅ Results written to: {output_path}")
        print(f"   {len(actionable)} actionable discrepancies saved")
        
    elif dry_run:
        # Just print summary
        print("\n[DRY RUN] Would send to Zoho:")
        for d in actionable[:5]:  # Show first 5
            print(f"  - {d['driver_name'] or 'Unknown'}: {d['distance_meters']}m ({d['tier']})")
        if len(actionable) > 5:
            print(f"  ... and {len(actionable) - 5} more")
            
    else:
        # Send to Zoho
        zoho = ZohoClient()
        
        if not zoho.is_configured():
            print("\n⚠️  Zoho not configured. Falling back to JSON output.")
            fallback_path = Path("data/output/discrepancies.json")
            fallback_path.parent.mkdir(parents=True, exist_ok=True)
            with open(fallback_path, "w") as f:
                json.dump(actionable, f, indent=2)
            print(f"   Results saved to: {fallback_path}")
        else:
            print(f"\nSending {len(actionable)} records to Zoho Creator...")
            results = zoho.add_discrepancies_bulk(actionable)
            success = sum(1 for r in results if r["success"])
            print(f"✅ {success}/{len(actionable)} records sent successfully")
    
    # Exit with warning if escalations found
    if tier_counts.get("escalate", 0) > 0:
        print(f"\n⚠️  {tier_counts['escalate']} ESCALATION(s) require immediate review!")
        sys.exit(2)
    
    sys.exit(0)


if __name__ == "__main__":
    main()
