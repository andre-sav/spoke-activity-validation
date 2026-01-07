"""
Spoke Activity Validation - API Probe

Verifies API connectivity and confirms that attemptedLocation data is available.
Run this first to ensure the validation system will work.

Usage:
    python -m src.probe
"""

import sys
import json
import logging
from datetime import date, timedelta
from typing import Optional, Dict, Any

import config
from src.spoke_client import SpokeClient, SpokeAPIError
from src.geo_utils import extract_coordinates, haversine_distance, format_distance

# Configure logging
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format=config.LOG_FORMAT,
    datefmt=config.LOG_DATE_FORMAT
)
logger = logging.getLogger(__name__)


def probe_api() -> Dict[str, Any]:
    """
    Probe the Spoke API to verify connectivity and data availability.
    
    Returns:
        Dictionary with probe results including:
        - connection_ok: bool
        - plans_found: int
        - stops_with_location: int
        - sample_discrepancy: dict (if found)
    """
    results = {
        "connection_ok": False,
        "plans_found": 0,
        "stops_found": 0,
        "stops_attempted": 0,
        "stops_with_attempted_location": 0,
        "sample_stop": None,
        "sample_discrepancy": None,
        "errors": []
    }
    
    try:
        client = SpokeClient()
        logger.info("Testing API connection...")
        client.test_connection()
        results["connection_ok"] = True
        logger.info("✓ API connection successful")
    except SpokeAPIError as e:
        results["errors"].append(f"Connection failed: {e}")
        logger.error(f"✗ API connection failed: {e}")
        return results

    # Look at plans from the last 7 days
    end_date = date.today()
    start_date = end_date - timedelta(days=7)
    logger.info(f"Fetching plans from {start_date} to {end_date}...")
    
    try:
        plans = list(client.list_plans(starts_gte=start_date, starts_lte=end_date))
        results["plans_found"] = len(plans)
        logger.info(f"✓ Found {len(plans)} plans in date range")
        
        if not plans:
            results["errors"].append("No plans found in the last 7 days")
            logger.warning("No plans found - try a different date range")
            return results
    except SpokeAPIError as e:
        results["errors"].append(f"Failed to list plans: {e}")
        logger.error(f"✗ Failed to list plans: {e}")
        return results
    
    # Check stops in the first few plans
    for plan in plans[:5]:  # Check up to 5 plans
        plan_id = plan.get("id", "").replace("plans/", "")
        plan_title = plan.get("title", "Untitled")
        logger.info(f"Checking plan: {plan_title} ({plan_id})")
        
        try:
            for stop in client.list_stops(plan_id):
                results["stops_found"] += 1
                delivery_info = stop.get("deliveryInfo", {})
                
                if not delivery_info or not delivery_info.get("attempted"):
                    continue
                
                results["stops_attempted"] += 1
                
                # Check for attemptedLocation
                attempted_loc = delivery_info.get("attemptedLocation", {})
                if attempted_loc:
                    actual_lat, actual_lon = extract_coordinates(attempted_loc)
                    if actual_lat and actual_lon:
                        results["stops_with_attempted_location"] += 1
                        
                        # Save sample stop if we haven't yet
                        if not results["sample_stop"]:
                            results["sample_stop"] = {
                                "stop_id": stop.get("id"),
                                "plan_id": plan_id,
                                "address": stop.get("address", {}).get("address"),
                                "attempted_location": attempted_loc,
                                "attempted_at": delivery_info.get("attemptedAt"),
                                "state": delivery_info.get("state")
                            }
                        
                        # Calculate discrepancy for sample
                        if not results["sample_discrepancy"]:
                            planned_lat, planned_lon = extract_coordinates(stop.get("address", {}))
                            if planned_lat and planned_lon:
                                distance = haversine_distance(
                                    planned_lat, planned_lon,
                                    actual_lat, actual_lon
                                )
                                results["sample_discrepancy"] = {
                                    "stop_id": stop.get("id"),
                                    "planned_coords": (planned_lat, planned_lon),
                                    "actual_coords": (actual_lat, actual_lon),
                                    "distance_meters": round(distance, 1),
                                    "distance_formatted": format_distance(distance)
                                }
                        
        except SpokeAPIError as e:
            logger.warning(f"Failed to fetch stops for plan {plan_id}: {e}")
            continue
    
    # Log summary
    logger.info("=" * 50)
    logger.info("PROBE RESULTS:")
    logger.info(f"  Plans found: {results['plans_found']}")
    logger.info(f"  Stops found: {results['stops_found']}")
    logger.info(f"  Stops attempted: {results['stops_attempted']}")
    logger.info(f"  Stops with GPS location: {results['stops_with_attempted_location']}")
    
    if results["stops_with_attempted_location"] > 0:
        pct = (results["stops_with_attempted_location"] / results["stops_attempted"]) * 100
        logger.info(f"  GPS coverage: {pct:.1f}%")
        logger.info("✓ attemptedLocation data IS available - validation system will work!")
    else:
        logger.warning("✗ No stops with attemptedLocation found - validation may not work")
        results["errors"].append("No attemptedLocation data found in completed stops")
    
    return results


def main():
    """Run the probe and display results."""
    print("\n" + "=" * 60)
    print("SPOKE ACTIVITY VALIDATION - API PROBE")
    print("=" * 60 + "\n")
    
    results = probe_api()
    
    print("\n" + "-" * 60)
    print("DETAILED RESULTS:")
    print("-" * 60)
    print(json.dumps(results, indent=2, default=str))
    
    if results["errors"]:
        print("\n⚠️  ERRORS:")
        for error in results["errors"]:
            print(f"   - {error}")
        sys.exit(1)
    
    if results["stops_with_attempted_location"] > 0:
        print("\n✅ PROBE SUCCESSFUL - Ready to build validation system!")
        sys.exit(0)
    else:
        print("\n⚠️  PROBE INCOMPLETE - No GPS data found (may need more data)")
        sys.exit(1)


if __name__ == "__main__":
    main()
