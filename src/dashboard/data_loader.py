"""
Dashboard Data Loader

Handles API calls to Spoke with Streamlit caching for performance.
"""

import streamlit as st
import pandas as pd
from datetime import date, datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import config
from src.spoke_client import SpokeClient, SpokeAPIError
from src.geo_utils import extract_coordinates, haversine_distance
from src.validator import classify_discrepancy


@st.cache_data(ttl=300)  # Cache for 5 minutes
def get_plans(start_date: date, end_date: date) -> List[Dict[str, Any]]:
    """Fetch plans from Spoke API with caching."""
    client = SpokeClient()
    plans = list(client.list_plans(starts_gte=start_date, starts_lte=end_date))
    return plans


@st.cache_data(ttl=300)
def get_stops_for_plan(plan_id: str) -> List[Dict[str, Any]]:
    """Fetch stops for a specific plan with caching."""
    client = SpokeClient()
    stops = list(client.list_stops(plan_id))
    return stops


def analyze_stop(stop: Dict[str, Any], plan_title: str, plan_id: str) -> Optional[Dict[str, Any]]:
    """
    Analyze a single stop for GPS discrepancy.
    
    Returns a dict with analysis results, or None if stop can't be analyzed.
    """
    delivery_info = stop.get("deliveryInfo", {})
    
    # Skip if not attempted
    if not delivery_info or not delivery_info.get("attempted"):
        return None
    
    # Get planned coordinates
    address_data = stop.get("address", {})
    planned_lat, planned_lon = extract_coordinates(address_data)
    if not planned_lat or not planned_lon:
        return None
    
    # Get actual coordinates
    attempted_loc = delivery_info.get("attemptedLocation", {})
    actual_lat, actual_lon = extract_coordinates(attempted_loc)
    if not actual_lat or not actual_lon:
        return None
    
    # Calculate distance
    distance = haversine_distance(planned_lat, planned_lon, actual_lat, actual_lon)
    tier = classify_discrepancy(distance)
    
    # Parse timestamp
    attempted_at = delivery_info.get("attemptedAt")
    if attempted_at:
        try:
            attempted_dt = datetime.fromtimestamp(attempted_at)
        except (ValueError, TypeError, OSError):
            attempted_dt = None
    else:
        attempted_dt = None
    
    return {
        "stop_id": stop.get("id", ""),
        "plan_id": plan_id,
        "plan_title": plan_title,
        "address": address_data.get("address", ""),
        "planned_lat": planned_lat,
        "planned_lon": planned_lon,
        "actual_lat": actual_lat,
        "actual_lon": actual_lon,
        "distance_meters": round(distance, 1),
        "tier": tier,
        "delivery_state": delivery_info.get("state", ""),
        "attempted_at": attempted_dt,
        "recipient": stop.get("recipient", {}).get("name", ""),
    }


@st.cache_data(ttl=300, show_spinner="Loading activity data...")
def load_all_activity(start_date: date, end_date: date) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Load all activity data for the date range.
    
    Returns:
        - DataFrame with all analyzed stops
        - Summary dict with statistics
    """
    plans = get_plans(start_date, end_date)
    
    all_stops = []
    total_stops = 0
    attempted_stops = 0
    
    for plan in plans:
        plan_id = plan.get("id", "").replace("plans/", "")
        plan_title = plan.get("title", "Untitled")
        
        try:
            stops = get_stops_for_plan(plan_id)
            total_stops += len(stops)
            
            for stop in stops:
                delivery_info = stop.get("deliveryInfo", {})
                if delivery_info and delivery_info.get("attempted"):
                    attempted_stops += 1
                    
                    analysis = analyze_stop(stop, plan_title, plan_id)
                    if analysis:
                        all_stops.append(analysis)
        except SpokeAPIError:
            continue
    
    df = pd.DataFrame(all_stops) if all_stops else pd.DataFrame()
    
    # Calculate summary stats
    summary = {
        "plans_count": len(plans),
        "total_stops": total_stops,
        "attempted_stops": attempted_stops,
        "analyzed_stops": len(df),
        "normal_count": len(df[df["tier"] == "normal"]) if len(df) > 0 else 0,
        "review_count": len(df[df["tier"] == "review"]) if len(df) > 0 else 0,
        "escalate_count": len(df[df["tier"] == "escalate"]) if len(df) > 0 else 0,
        "date_range": f"{start_date} to {end_date}",
    }
    
    return df, summary


def get_plan_options(df: pd.DataFrame) -> List[str]:
    """Get list of unique plan titles for dropdown."""
    if df.empty:
        return []
    return sorted(df["plan_title"].unique().tolist())


def filter_by_plan(df: pd.DataFrame, plan_title: str) -> pd.DataFrame:
    """Filter DataFrame to specific plan."""
    return df[df["plan_title"] == plan_title].copy()


def get_escalations_by_plan(df: pd.DataFrame) -> pd.DataFrame:
    """Get escalation counts grouped by plan."""
    if df.empty:
        return pd.DataFrame()
    
    escalations = df[df["tier"] == "escalate"]
    if escalations.empty:
        return pd.DataFrame()
    
    grouped = escalations.groupby("plan_title").agg(
        count=("stop_id", "count"),
        max_distance=("distance_meters", "max"),
        avg_distance=("distance_meters", "mean"),
    ).reset_index()
    
    return grouped.sort_values("count", ascending=False)


def get_daily_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Get daily discrepancy counts for trend chart."""
    if df.empty or "attempted_at" not in df.columns:
        return pd.DataFrame()
    
    df_with_date = df.dropna(subset=["attempted_at"]).copy()
    if df_with_date.empty:
        return pd.DataFrame()
    
    df_with_date["date"] = pd.to_datetime(df_with_date["attempted_at"]).dt.date
    
    daily = df_with_date.groupby(["date", "tier"]).size().unstack(fill_value=0)
    daily = daily.reset_index()
    
    return daily
