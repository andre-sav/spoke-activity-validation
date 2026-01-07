"""
Spoke Activity Validation Dashboard

Design Principles:
- Scale: Escalations prominent, map is primary visual
- Hierarchy: Alert → KPIs → Primary content → Secondary details  
- Balance: Flexible columns that adapt to content
- Contrast: Dark theme + semantic status colors
- Gestalt: Related items grouped in cards
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date, timedelta
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import config
from src.cache import ActivityCache
from sync_cache import sync_data_with_progress

# =============================================================================
# CONSTANTS
# =============================================================================
METERS_PER_MILE = 1609.34

def meters_to_miles(m): 
    return m / METERS_PER_MILE

# =============================================================================
# COLORS
# =============================================================================
COLORS = {
    "bg": "#0f0f14",
    "card": "#1a1a22",
    "border": "#2a2a35",
    "text": "#e8e8ed",
    "text_dim": "#888892",
    "normal": "#10b981",
    "review": "#f59e0b",
    "escalate": "#ef4444",
}

# =============================================================================
# CSS - Responsive, not forced fit
# =============================================================================
st.set_page_config(page_title="Activity Validator", page_icon="◉", layout="wide")

st.markdown(f"""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
    
    .stApp {{
        background: {COLORS["bg"]};
        font-family: 'Inter', sans-serif;
    }}
    
    /* Clean up Streamlit defaults */
    #MainMenu, footer, header {{visibility: hidden;}}
    .block-container {{
        padding: 1.5rem 2rem 2rem 2rem;
        max-width: 100%;
    }}
    
    /* Sidebar */
    section[data-testid="stSidebar"] {{
        background: {COLORS["card"]};
        border-right: 1px solid {COLORS["border"]};
    }}
    section[data-testid="stSidebar"] [data-testid="stMarkdown"] {{
        color: {COLORS["text_dim"]};
    }}
    
    /* Typography */
    h1, h2, h3 {{
        font-family: 'Inter', sans-serif !important;
        color: {COLORS["text"]} !important;
    }}
    
    /* Metrics */
    [data-testid="stMetric"] {{
        background: {COLORS["card"]};
        border: 1px solid {COLORS["border"]};
        border-radius: 8px;
        padding: 0.75rem 1rem;
    }}
    [data-testid="stMetricLabel"] {{
        color: {COLORS["text_dim"]} !important;
        font-size: 0.7rem !important;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }}
    [data-testid="stMetricValue"] {{
        color: {COLORS["text"]} !important;
        font-size: 1.5rem !important;
        font-weight: 600;
    }}
    
    /* Escalate metric highlight */
    .escalate-metric [data-testid="stMetric"] {{
        background: rgba(239, 68, 68, 0.1);
        border-color: {COLORS["escalate"]};
    }}
    .escalate-metric [data-testid="stMetricValue"] {{
        color: {COLORS["escalate"]} !important;
        font-size: 1.75rem !important;
    }}
    
    /* Alert banner */
    .alert-banner {{
        background: rgba(239, 68, 68, 0.1);
        border: 1px solid {COLORS["escalate"]};
        border-left: 4px solid {COLORS["escalate"]};
        border-radius: 8px;
        padding: 0.75rem 1.25rem;
        margin-bottom: 1rem;
        display: flex;
        align-items: center;
        gap: 1rem;
    }}
    .alert-count {{
        font-size: 1.75rem;
        font-weight: 700;
        color: {COLORS["escalate"]};
    }}
    .alert-text {{
        color: {COLORS["text"]};
        font-weight: 500;
    }}
    .alert-sub {{
        color: {COLORS["text_dim"]};
        font-size: 0.8rem;
    }}
    
    /* Cards */
    .card {{
        background: {COLORS["card"]};
        border: 1px solid {COLORS["border"]};
        border-radius: 10px;
        padding: 1rem 1.25rem;
        margin-bottom: 1rem;
    }}
    .card-title {{
        color: {COLORS["text_dim"]};
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        margin-bottom: 0.75rem;
    }}
    
    /* Status pills */
    .pill {{
        display: inline-block;
        padding: 0.25rem 0.7rem;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        text-transform: uppercase;
    }}
    .pill-normal {{ background: rgba(16,185,129,0.15); color: {COLORS["normal"]}; }}
    .pill-review {{ background: rgba(245,158,11,0.15); color: {COLORS["review"]}; }}
    .pill-escalate {{ background: rgba(239,68,68,0.15); color: {COLORS["escalate"]}; }}
    
    /* Remove extra gaps */
    .stSelectbox {{ margin-bottom: 0.5rem; }}
    div[data-testid="stHorizontalBlock"] {{ gap: 1rem; }}
</style>
""", unsafe_allow_html=True)

cache = ActivityCache()

# =============================================================================
# COMPONENTS
# =============================================================================

def alert_banner(count, total):
    if count > 0:
        pct = count / total * 100 if total else 0
        st.markdown(f"""
            <div class="alert-banner">
                <div class="alert-count">{count}</div>
                <div>
                    <div class="alert-text">Stops require immediate review</div>
                    <div class="alert-sub">{pct:.1f}% exceed 0.31 mi threshold</div>
                </div>
            </div>
        """, unsafe_allow_html=True)

def map_figure(df, height=500):
    """Create map with planned vs actual locations."""
    if df.empty:
        return None
    
    fig = go.Figure()
    
    # Planned (gray, smaller)
    fig.add_trace(go.Scattermapbox(
        lat=df["planned_lat"], lon=df["planned_lon"],
        mode="markers",
        marker=dict(size=7, color="#666"),
        name="Planned",
        hovertemplate="<b>Planned</b><br>%{text}<extra></extra>",
        text=df["address"]
    ))
    
    # Actual by tier
    for tier, color in [("normal", COLORS["normal"]), ("review", COLORS["review"]), ("escalate", COLORS["escalate"])]:
        t = df[df["tier"] == tier]
        if not t.empty:
            hover_text = [
                f"{meters_to_miles(d):.2f} mi<br>Planned: {plat:.5f}, {plon:.5f}<br>Actual: {alat:.5f}, {alon:.5f}"
                for d, plat, plon, alat, alon in zip(t["distance_meters"], t["planned_lat"], t["planned_lon"], t["actual_lat"], t["actual_lon"])
            ]
            fig.add_trace(go.Scattermapbox(
                lat=t["actual_lat"], lon=t["actual_lon"],
                mode="markers",
                marker=dict(size=10, color=color),
                name=tier.capitalize(),
                hovertemplate="<b>%{text}</b><extra></extra>",
                text=hover_text
            ))
    
    fig.update_layout(
        mapbox=dict(
            style="carto-darkmatter",
            center=dict(lat=df["planned_lat"].mean(), lon=df["planned_lon"].mean()),
            zoom=10
        ),
        margin=dict(l=0, r=0, t=0, b=0),
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        legend=dict(
            yanchor="top", y=0.98, xanchor="left", x=0.01,
            bgcolor="rgba(26,26,34,0.9)",
            font=dict(color=COLORS["text_dim"], size=11)
        )
    )
    return fig

def bar_chart(df, x, y, color, height=250):
    """Horizontal bar chart."""
    fig = go.Figure(go.Bar(
        x=df[x], y=df[y], orientation='h',
        marker=dict(color=color)
    ))
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=10, t=5, b=5),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORS["text_dim"], size=11),
        xaxis=dict(gridcolor=COLORS["border"], showgrid=True),
        yaxis=dict(gridcolor=COLORS["border"]),
        bargap=0.35
    )
    return fig

# =============================================================================
# SIDEBAR
# =============================================================================

with st.sidebar:
    st.markdown("### ◉ Activity Validator")
    st.caption("GPS Discrepancy Detection")
    st.markdown("---")
    
    # Date range
    st.markdown("**Date Range**")
    days = st.radio("Period", [7, 14, 30, 60, 90], index=4, horizontal=True, label_visibility="collapsed")
    end_date = date.today()
    start_date = end_date - timedelta(days=days)
    c1, c2 = st.columns(2)
    start_date = c1.date_input("From", start_date, label_visibility="collapsed")
    end_date = c2.date_input("To", end_date, label_visibility="collapsed")
    
    st.markdown("---")
    
    # Operative filter
    st.markdown("**Field Operative**")
    drivers = [d for d in cache.get_drivers_with_min_stops(100) if d not in config.EXCLUDED_OPERATIVES]
    selected = st.selectbox("Select", ["All Operatives"] + drivers, label_visibility="collapsed")
    st.caption(f"{len(drivers)} operatives with 100+ stops")
    
    st.markdown("---")
    
    # Cache info
    stats = cache.get_stats()
    c1, c2 = st.columns(2)
    c1.metric("Cached", f"{stats['total_stops']:,}")
    c2.metric("Plans", stats['total_plans'])
    
    with st.expander("Sync", expanded=False):
        sync_days = st.selectbox("Period", [7, 14, 30, 60, 90], index=4, label_visibility="collapsed")
        
        col_sync, col_clear = st.columns(2)
        
        if col_sync.button("⟳ Sync Now", use_container_width=True):
            sync_end = date.today()
            sync_start = sync_end - timedelta(days=sync_days)
            
            progress_bar = st.progress(0.0)
            status_text = st.empty()
            
            for status, progress, detail in sync_data_with_progress(sync_start, sync_end):
                progress_bar.progress(progress)
                status_text.caption(f"{status}: {detail}")
            
            st.success("Sync complete!")
            st.rerun()
        
        if col_clear.button("🗑 Clear", use_container_width=True):
            cache.clear_cache()
            st.rerun()
    
    st.markdown("---")
    st.markdown("**Distance to Target**")
    st.markdown(f"""
        <div style="font-size:0.95rem; color:{COLORS['text']}; line-height:2;">
            <span class="pill pill-normal">Normal</span> &lt;0.16 mi<br>
            <span class="pill pill-review">Review</span> 0.16–0.31 mi<br>
            <span class="pill pill-escalate">Escalate</span> &gt;0.31 mi
        </div>
    """, unsafe_allow_html=True)

# =============================================================================
# MAIN CONTENT
# =============================================================================

df = cache.get_stops(start_date, end_date)

# Exclude operatives from config
df = df[~df["driver_name"].isin(config.EXCLUDED_OPERATIVES)]

if df.empty:
    st.warning("No data available. Run: `python sync_cache.py --days 90`")
    st.stop()

# Filter
is_individual = selected != "All Operatives"
filtered = df[df["driver_name"] == selected] if is_individual else df

if filtered.empty:
    st.warning(f"No data for {selected} in this period.")
    st.stop()

# Counts
total = len(filtered)
normal = len(filtered[filtered["tier"] == "normal"])
review = len(filtered[filtered["tier"] == "review"])
escalate = len(filtered[filtered["tier"] == "escalate"])

# Header
st.caption(f"{selected} · {start_date.strftime('%b %d')} – {end_date.strftime('%b %d, %Y')}")

# Alert
alert_banner(escalate, total)

# KPIs
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Stops", f"{total:,}")
c2.metric("Normal", f"{normal:,}")
c3.metric("Review", f"{review:,}")
with c4:
    st.markdown('<div class="escalate-metric">', unsafe_allow_html=True)
    st.metric("Escalations", f"{escalate:,}")
    st.markdown('</div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# =============================================================================
# INDIVIDUAL OPERATIVE VIEW
# =============================================================================
if is_individual:
    # Route selector
    operative_routes = sorted(filtered["plan_title"].unique().tolist())
    selected_route = st.selectbox(
        "Select route", 
        ["All Routes"] + operative_routes, 
        label_visibility="collapsed",
        key="individual_route"
    )
    
    # Dynamic card title
    card_title = f"All Routes – {selected}" if selected_route == "All Routes" else selected_route
    st.markdown(f'<div class="card"><div class="card-title">{card_title}</div>', unsafe_allow_html=True)
    
    # Filter by route first
    route_df = filtered if selected_route == "All Routes" else filtered[filtered["plan_title"] == selected_route]
    
    # Then filter by tier
    tiers = st.multiselect("Show tiers", ["normal", "review", "escalate"], 
                           default=["review", "escalate"], label_visibility="collapsed")
    map_df = route_df[route_df["tier"].isin(tiers)] if tiers else route_df
    
    fig = map_figure(map_df, height=400)
    if fig:
        st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})
    else:
        st.info("No stops to display")
    st.markdown('</div>', unsafe_allow_html=True)
    
    # Secondary: Two columns below
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown('<div class="card"><div class="card-title">Escalations by Route</div>', unsafe_allow_html=True)
        esc = filtered[filtered["tier"] == "escalate"]
        if not esc.empty:
            chart = esc.groupby("plan_title").size().reset_index(name="count")
            chart = chart.sort_values("count", ascending=True).tail(8)
            chart["plan_title"] = chart["plan_title"].str[:30]
            st.plotly_chart(bar_chart(chart, "count", "plan_title", COLORS["escalate"]), 
                          use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("No escalations in this period")
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        st.markdown('<div class="card"><div class="card-title">Highest Discrepancies</div>', unsafe_allow_html=True)
        top = filtered.nlargest(10, "distance_meters")[["plan_title", "address", "distance_meters", "tier", "planned_lat", "planned_lon", "actual_lat", "actual_lon"]]
        top["distance_meters"] = top["distance_meters"].apply(lambda x: f"{meters_to_miles(x):.2f} mi")
        top["coordinates"] = top.apply(lambda r: f"P: {r['planned_lat']:.5f}, {r['planned_lon']:.5f} → A: {r['actual_lat']:.5f}, {r['actual_lon']:.5f}", axis=1)
        top = top[["plan_title", "address", "distance_meters", "coordinates", "tier"]]
        top.columns = ["Route", "Intended Address", "Distance", "Coordinates (Planned & Actual)", "Tier"]
        st.dataframe(top, use_container_width=True, hide_index=True, height=280)
        st.markdown('</div>', unsafe_allow_html=True)

# =============================================================================
# ALL OPERATIVES VIEW
# =============================================================================
else:
    col1, col2 = st.columns(2)
    
    with col1:
        # Chart: By Operative
        st.markdown('<div class="card"><div class="card-title">Escalations by Operative</div>', unsafe_allow_html=True)
        esc = filtered[filtered["tier"] == "escalate"]
        if not esc.empty:
            chart = esc.groupby("driver_name").size().reset_index(name="count")
            chart = chart.sort_values("count", ascending=True).tail(10)
            st.plotly_chart(bar_chart(chart, "count", "driver_name", COLORS["escalate"], height=280),
                          use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("No escalations")
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Chart: By Route
        st.markdown('<div class="card"><div class="card-title">Escalations by Route</div>', unsafe_allow_html=True)
        if not esc.empty:
            # Get route with driver name
            route_driver = esc.groupby(["plan_title", "driver_name"]).size().reset_index(name="count")
            route_driver = route_driver.sort_values("count", ascending=True).tail(10)
            route_driver["label"] = route_driver.apply(lambda r: f"{r['plan_title'][:25]} ({r['driver_name']})", axis=1)
            st.plotly_chart(bar_chart(route_driver, "count", "label", COLORS["review"], height=280),
                          use_container_width=True, config={"displayModeBar": False})
        else:
            st.caption("No escalations")
        st.markdown('</div>', unsafe_allow_html=True)
    
    with col2:
        # Route drill-down
        st.markdown('<div class="card"><div class="card-title">Route Drill-Down</div>', unsafe_allow_html=True)
        
        # Build route labels with driver names
        route_info = filtered.groupby("plan_title")["driver_name"].first().reset_index()
        route_info["label"] = route_info.apply(lambda r: f"{r['plan_title']} ({r['driver_name']})", axis=1)
        route_info = route_info.sort_values("label")
        
        route_labels = route_info["label"].tolist()
        label_to_plan = dict(zip(route_info["label"], route_info["plan_title"]))
        
        selected_label = st.selectbox("Select route", route_labels, label_visibility="collapsed")
        route = label_to_plan[selected_label]
        route_df = filtered[filtered["plan_title"] == route]
        
        # Route stats
        r1, r2, r3 = st.columns(3)
        r1.metric("Stops", len(route_df))
        r2.metric("Escalate", len(route_df[route_df["tier"] == "escalate"]))
        max_mi = meters_to_miles(route_df["distance_meters"].max()) if len(route_df) > 0 else 0
        r3.metric("Max Dist", f"{max_mi:.2f} mi")
        
        # Tier filter for route
        tiers = st.multiselect("Tiers", ["normal", "review", "escalate"], 
                               default=["review", "escalate"], label_visibility="collapsed", key="route_tiers")
        route_df = route_df[route_df["tier"].isin(tiers)] if tiers else route_df
        
        # Route map
        fig = map_figure(route_df, height=350)
        if fig:
            st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})
        else:
            st.info("No stops for selected tiers")
        
        st.markdown('</div>', unsafe_allow_html=True)
