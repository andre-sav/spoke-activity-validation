"""
Reusable Streamlit UI components.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import config


def render_metric_cards(summary: Dict[str, Any]):
    """Render the top summary metric cards."""
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            label="Stops Analyzed",
            value=summary["analyzed_stops"],
            help=f"Out of {summary['attempted_stops']} attempted stops"
        )
    
    with col2:
        st.metric(
            label="Normal",
            value=summary["normal_count"],
            help=f"< {config.THRESHOLD_REVIEW_METERS}m from planned"
        )
    
    with col3:
        st.metric(
            label="Review",
            value=summary["review_count"],
            help=f"{config.THRESHOLD_REVIEW_METERS}-{config.THRESHOLD_ESCALATE_METERS}m"
        )
    
    with col4:
        st.metric(
            label="🚨 Escalate",
            value=summary["escalate_count"],
            delta=None if summary["escalate_count"] == 0 else "Needs Review",
            delta_color="inverse",
            help=f"> {config.THRESHOLD_ESCALATE_METERS}m from planned"
        )


def render_escalations_chart(escalations_df: pd.DataFrame):
    """Render horizontal bar chart of escalations by plan."""
    if escalations_df.empty:
        st.info("No escalations found in this period.")
        return
    
    # Take top 10
    top_10 = escalations_df.head(10)
    
    fig = px.bar(
        top_10,
        y="plan_title",
        x="count",
        orientation="h",
        color="max_distance",
        color_continuous_scale="Reds",
        labels={
            "plan_title": "Route",
            "count": "Escalations",
            "max_distance": "Max Distance (m)"
        },
    )
    
    fig.update_layout(
        height=400,
        yaxis=dict(autorange="reversed"),
        margin=dict(l=20, r=20, t=20, b=20),
        coloraxis_colorbar=dict(title="Max Dist (m)")
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_trend_chart(trend_df: pd.DataFrame):
    """Render line chart showing daily discrepancy trend."""
    if trend_df.empty:
        st.info("No trend data available.")
        return
    
    # Melt for plotting
    fig = go.Figure()
    
    if "normal" in trend_df.columns:
        fig.add_trace(go.Scatter(
            x=trend_df["date"],
            y=trend_df["normal"],
            name="Normal",
            line=dict(color="green"),
            stackgroup="one"
        ))
    
    if "review" in trend_df.columns:
        fig.add_trace(go.Scatter(
            x=trend_df["date"],
            y=trend_df["review"],
            name="Review",
            line=dict(color="orange"),
            stackgroup="one"
        ))
    
    if "escalate" in trend_df.columns:
        fig.add_trace(go.Scatter(
            x=trend_df["date"],
            y=trend_df["escalate"],
            name="Escalate",
            line=dict(color="red"),
            stackgroup="one"
        ))
    
    fig.update_layout(
        height=300,
        margin=dict(l=20, r=20, t=20, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        xaxis_title="Date",
        yaxis_title="Stop Count"
    )
    
    st.plotly_chart(fig, use_container_width=True)


def render_stop_table(df: pd.DataFrame):
    """Render detailed stop table with formatting."""
    if df.empty:
        st.info("No stops to display.")
        return
    
    # Prepare display DataFrame
    display_df = df[[
        "address",
        "distance_meters",
        "tier",
        "delivery_state",
        "attempted_at",
        "recipient"
    ]].copy()
    
    display_df.columns = [
        "Address",
        "Distance (m)",
        "Tier",
        "Status",
        "Attempted At",
        "Recipient"
    ]
    
    # Truncate address
    display_df["Address"] = display_df["Address"].apply(
        lambda x: x[:50] + "..." if len(str(x)) > 50 else x
    )
    
    # Format distance
    display_df["Distance (m)"] = display_df["Distance (m)"].apply(
        lambda x: f"{x:,.0f}"
    )
    
    # Style the tier column
    def style_tier(tier):
        colors = {
            "normal": "background-color: #d4edda",
            "review": "background-color: #fff3cd",
            "escalate": "background-color: #f8d7da",
        }
        return colors.get(tier, "")
    
    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "Tier": st.column_config.TextColumn(
                "Tier",
                help="Discrepancy classification"
            ),
            "Distance (m)": st.column_config.TextColumn(
                "Distance (m)",
                help="Distance between planned and actual GPS"
            ),
        }
    )


def render_plan_summary(df: pd.DataFrame, plan_title: str):
    """Render summary stats for a specific plan."""
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Total Stops", len(df))
    
    with col2:
        escalate_count = len(df[df["tier"] == "escalate"])
        st.metric("Escalations", escalate_count)
    
    with col3:
        max_dist = df["distance_meters"].max() if len(df) > 0 else 0
        st.metric("Max Distance", f"{max_dist:,.0f}m")
    
    with col4:
        avg_dist = df["distance_meters"].mean() if len(df) > 0 else 0
        st.metric("Avg Distance", f"{avg_dist:,.0f}m")


def render_tier_filter() -> list:
    """Render tier filter checkboxes and return selected tiers."""
    st.write("**Filter by Tier:**")
    col1, col2, col3 = st.columns(3)
    
    tiers = []
    with col1:
        if st.checkbox("Normal", value=False):
            tiers.append("normal")
    with col2:
        if st.checkbox("Review", value=True):
            tiers.append("review")
    with col3:
        if st.checkbox("Escalate", value=True):
            tiers.append("escalate")
    
    return tiers if tiers else ["normal", "review", "escalate"]
