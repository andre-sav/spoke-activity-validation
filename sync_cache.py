#!/usr/bin/env python3
"""
Sync data from Spoke API to local SQLite cache.

Can be run standalone or imported by Streamlit app.

Usage (CLI):
    python sync_cache.py          # Sync last 7 days
    python sync_cache.py --days 30   # Sync last 30 days
    python sync_cache.py --refresh   # Force refresh (clear cache first)
"""

import argparse
from datetime import date, timedelta
from typing import Generator, Tuple

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import config
from src.spoke_client import SpokeClient, SpokeAPIError
from src.geo_utils import extract_coordinates, haversine_distance
from src.validator import classify_discrepancy
from src.cache import ActivityCache


def sync_data_with_progress(
    start_date: date, 
    end_date: date, 
    force_refresh: bool = False
) -> Generator[Tuple[str, float, str], None, dict]:
    """
    Sync data from Spoke API to cache, yielding progress updates.
    
    Yields: (status, progress_fraction, detail_message)
    Returns: dict with sync stats
    """
    cache = ActivityCache()
    client = SpokeClient()
    
    yield ("Fetching plans...", 0.0, f"Date range: {start_date} to {end_date}")
    
    # Get plans from API
    try:
        api_plans = list(client.list_plans(starts_gte=start_date, starts_lte=end_date))
    except SpokeAPIError as e:
        yield ("Error", 0.0, f"API error: {e}")
        return {"error": str(e), "plans_fetched": 0, "stops_cached": 0}
    
    total_plans = len(api_plans)
    yield ("Found plans", 0.05, f"{total_plans} plans in date range")
    
    if force_refresh:
        cache.clear_date_range(start_date, end_date)
        cached_plan_ids = set()
    else:
        cached_plan_ids = set(cache.get_cached_plans(start_date, end_date))
    
    # Filter to uncached plans
    plans_to_fetch = [p for p in api_plans if p.get("id", "").replace("plans/", "") not in cached_plan_ids]
    
    if not plans_to_fetch:
        yield ("Complete", 1.0, "All plans already cached")
        return {"plans_fetched": 0, "stops_cached": 0, "skipped": total_plans}
    
    yield ("Syncing", 0.1, f"{len(plans_to_fetch)} new plans to fetch")
    
    total_stops = 0
    errors = 0
    
    for i, plan in enumerate(plans_to_fetch):
        progress = 0.1 + (0.9 * (i / len(plans_to_fetch)))
        
        plan_id = plan.get("id", "").replace("plans/", "")
        plan_title = plan.get("title", "Untitled")
        
        # Parse plan date
        starts = plan.get("starts", {})
        plan_date = date(starts.get("year", 2025), starts.get("month", 1), starts.get("day", 1))
        
        # Extract driver info
        plan_drivers = plan.get("drivers", [])
        if plan_drivers:
            driver_info = plan_drivers[0]
            driver_name = driver_info.get("name") or driver_info.get("displayName") or "Unknown"
        else:
            driver_name = "Unassigned"
        
        yield ("Syncing", progress, f"[{i+1}/{len(plans_to_fetch)}] {plan_title[:40]}")
        
        try:
            # Save plan to cache
            cache.save_plan(plan_id, plan_title, plan_date, driver_name)
            
            # Fetch stops
            stops = list(client.list_stops(plan_id))
            new_stops = []
            
            for stop in stops:
                delivery_info = stop.get("deliveryInfo", {})
                
                if not delivery_info or not delivery_info.get("attempted"):
                    continue
                
                # Get coordinates
                address_data = stop.get("address", {})
                planned_lat, planned_lon = extract_coordinates(address_data)
                
                attempted_loc = delivery_info.get("attemptedLocation", {})
                actual_lat, actual_lon = extract_coordinates(attempted_loc)
                
                if not all([planned_lat, planned_lon, actual_lat, actual_lon]):
                    continue
                
                # Calculate distance
                distance = haversine_distance(planned_lat, planned_lon, actual_lat, actual_lon)
                tier = classify_discrepancy(distance)
                
                new_stops.append({
                    "stop_id": stop.get("id", ""),
                    "plan_id": plan_id,
                    "plan_title": plan_title,
                    "driver_name": driver_name,
                    "address": address_data.get("address", "")[:80],
                    "planned_lat": planned_lat,
                    "planned_lon": planned_lon,
                    "actual_lat": actual_lat,
                    "actual_lon": actual_lon,
                    "distance_meters": round(distance, 1),
                    "tier": tier,
                    "delivery_state": delivery_info.get("state", ""),
                    "attempted_date": plan_date.isoformat(),
                })
            
            if new_stops:
                cache.save_stops(new_stops)
                total_stops += len(new_stops)
                
        except SpokeAPIError as e:
            errors += 1
            continue
    
    yield ("Complete", 1.0, f"Cached {total_stops} stops from {len(plans_to_fetch)} plans")
    
    return {
        "plans_fetched": len(plans_to_fetch),
        "stops_cached": total_stops,
        "errors": errors
    }


def sync_data(start_date: date, end_date: date, force_refresh: bool = False):
    """Sync data from Spoke API to cache (CLI version with print output)."""
    
    print(f"Syncing data from {start_date} to {end_date}")
    print(f"Force refresh: {force_refresh}")
    print("-" * 50)
    
    for status, progress, detail in sync_data_with_progress(start_date, end_date, force_refresh):
        pct = int(progress * 100)
        print(f"[{pct:3d}%] {status}: {detail}")
    
    # Show cache stats
    cache = ActivityCache()
    stats = cache.get_stats()
    print("-" * 50)
    print(f"Cache totals:")
    print(f"  Plans: {stats['total_plans']}")
    print(f"  Stops: {stats['total_stops']}")


def main():
    parser = argparse.ArgumentParser(description="Sync Spoke data to cache")
    parser.add_argument("--days", type=int, default=7, help="Number of days to sync (default: 7)")
    parser.add_argument("--refresh", action="store_true", help="Force refresh (clear cache first)")
    args = parser.parse_args()
    
    end_date = date.today()
    start_date = end_date - timedelta(days=args.days)
    
    sync_data(start_date, end_date, force_refresh=args.refresh)


if __name__ == "__main__":
    main()
