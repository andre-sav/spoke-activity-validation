"""
Map rendering components using Folium.
"""

import folium
from folium import plugins
import pandas as pd
from typing import Optional

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import config


def get_marker_color(tier: str) -> str:
    """Get marker color based on discrepancy tier."""
    colors = {
        "normal": "green",
        "review": "orange",
        "escalate": "red",
    }
    return colors.get(tier, "gray")


def create_route_map(df: pd.DataFrame, plan_title: str = "") -> Optional[folium.Map]:
    """
    Create a Folium map showing planned vs actual locations for a route.
    
    Args:
        df: DataFrame with planned_lat/lon and actual_lat/lon columns
        plan_title: Title to show in map
    
    Returns:
        Folium Map object or None if no data
    """
    if df.empty:
        return None
    
    # Calculate center point
    all_lats = list(df["planned_lat"]) + list(df["actual_lat"])
    all_lons = list(df["planned_lon"]) + list(df["actual_lon"])
    center_lat = sum(all_lats) / len(all_lats)
    center_lon = sum(all_lons) / len(all_lons)
    
    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=12,
        tiles="CartoDB positron"
    )
    
    # Add planned locations (blue markers)
    planned_group = folium.FeatureGroup(name="📍 Planned Locations")
    for _, row in df.iterrows():
        folium.CircleMarker(
            location=[row["planned_lat"], row["planned_lon"]],
            radius=8,
            color="blue",
            fill=True,
            fill_color="blue",
            fill_opacity=0.6,
            popup=folium.Popup(
                f"<b>Planned</b><br>{row['address'][:50]}...<br>",
                max_width=300
            ),
            tooltip="Planned location"
        ).add_to(planned_group)
    planned_group.add_to(m)
    
    # Add actual locations (colored by tier)
    actual_group = folium.FeatureGroup(name="🔴 Actual GPS Locations")
    for _, row in df.iterrows():
        color = get_marker_color(row["tier"])
        
        popup_html = f"""
        <b>Actual GPS</b><br>
        <b>Distance:</b> {row['distance_meters']:.0f}m<br>
        <b>Tier:</b> {row['tier'].upper()}<br>
        <b>Status:</b> {row['delivery_state']}<br>
        <b>Address:</b> {row['address'][:40]}...
        """
        
        folium.CircleMarker(
            location=[row["actual_lat"], row["actual_lon"]],
            radius=10,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.8,
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{row['tier'].upper()}: {row['distance_meters']:.0f}m"
        ).add_to(actual_group)
        
        # Draw line between planned and actual for escalations
        if row["tier"] in ["review", "escalate"]:
            folium.PolyLine(
                locations=[
                    [row["planned_lat"], row["planned_lon"]],
                    [row["actual_lat"], row["actual_lon"]]
                ],
                color=color,
                weight=2,
                opacity=0.6,
                dash_array="5, 10"
            ).add_to(m)
    
    actual_group.add_to(m)
    
    # Add layer control
    folium.LayerControl().add_to(m)
    
    # Fit bounds to show all markers
    sw = [min(all_lats), min(all_lons)]
    ne = [max(all_lats), max(all_lons)]
    m.fit_bounds([sw, ne], padding=[20, 20])
    
    return m


def create_overview_map(df: pd.DataFrame) -> Optional[folium.Map]:
    """
    Create an overview map showing all escalations across all routes.
    
    Args:
        df: DataFrame with all stops (will filter to escalations)
    
    Returns:
        Folium Map object or None if no data
    """
    if df.empty:
        return None
    
    # Filter to escalations only
    escalations = df[df["tier"] == "escalate"]
    if escalations.empty:
        return None
    
    # Calculate center point
    center_lat = escalations["actual_lat"].mean()
    center_lon = escalations["actual_lon"].mean()
    
    # Create map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=5,
        tiles="CartoDB positron"
    )
    
    # Add markers for each escalation
    for _, row in escalations.iterrows():
        popup_html = f"""
        <b>{row['plan_title']}</b><br>
        <b>Distance:</b> {row['distance_meters']:.0f}m<br>
        <b>Status:</b> {row['delivery_state']}<br>
        <b>Address:</b> {row['address'][:50]}...
        """
        
        folium.Marker(
            location=[row["actual_lat"], row["actual_lon"]],
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=f"{row['plan_title'][:30]}: {row['distance_meters']:.0f}m",
            icon=folium.Icon(color="red", icon="exclamation-triangle", prefix="fa")
        ).add_to(m)
    
    return m
