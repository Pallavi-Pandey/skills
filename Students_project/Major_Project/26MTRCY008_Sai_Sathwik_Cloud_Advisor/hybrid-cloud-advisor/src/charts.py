"""
Module 5 - Cost Charts and Sensitivity Analysis (Plotly).

Creates clean, interactive, beginner-friendly visualisations:
    1. Monthly Cloud Cost Comparison bar chart (with budget line).
    2. Stacked Cost Component Breakdown chart (CAPEX, OPEX, Storage, Network, Staff, Overhead).
    3. Private vs. Public Break-Even chart across utilisation 10%-100%
       (including Hybrid and Community cloud curves + break-even annotation).
    4. Weighted Cloud Score comparison bar chart (highlighting eligible/ineligible).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd
import plotly.graph_objects as go

# Consistent accessible colour palette across all charts
MODEL_COLORS: Dict[str, str] = {
    "Public Cloud": "#2563EB",
    "Private Cloud": "#0F766E",
    "Hybrid Cloud": "#7C3AED",
    "Community Cloud": "#D97706",
}

OPTION_COLORS: Dict[str, str] = {
    "Public Cloud (On-Demand)": "#2563EB",
    "Public Cloud (1-Yr Reserved)": "#3B82F6",
    "Public Cloud (3-Yr Reserved)": "#60A5FA",
    "Public On-Demand": "#2563EB",
    "Public 1-Yr Reserved": "#3B82F6",
    "Public 3-Yr Reserved": "#60A5FA",
    "Private Cloud": "#0F766E",
    "Hybrid Cloud": "#7C3AED",
    "Community Cloud": "#D97706",
}


def create_cost_comparison_chart(
    options_df: pd.DataFrame,
    monthly_budget: float,
    currency: str = "USD",
) -> go.Figure:
    """Bar chart comparing estimated monthly cost for all 6 pricing options."""
    ordered = options_df.sort_values("total_monthly_usd", ascending=True)
    bar_colors = [
        MODEL_COLORS.get(model, "#64748B") for model in ordered["cloud_model"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=ordered["option_name"],
            y=ordered["total_monthly_usd"],
            marker_color=bar_colors,
            text=[f"${v:,.0f}" for v in ordered["total_monthly_usd"]],
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Monthly Cost: $%{y:,.2f}<extra></extra>",
            name="Estimated Monthly Cost",
        )
    )

    # Budget reference line
    fig.add_hline(
        y=monthly_budget,
        line_dash="dash",
        line_color="#DC2626",
        annotation_text=f"Monthly Budget: ${monthly_budget:,.0f}",
        annotation_position="top right",
    )

    max_val = max(float(ordered["total_monthly_usd"].max()), float(monthly_budget))
    fig.update_layout(
        title="Estimated Monthly Cloud Cost Comparison",
        xaxis_title="Deployment / Pricing Option",
        yaxis_title=f"Monthly Cost ({currency})",
        yaxis_range=[0, max_val * 1.18],
        template="plotly_white",
        showlegend=False,
        height=430,
        margin=dict(t=60, b=70, l=60, r=30),
    )
    return fig


def create_cost_breakdown_chart(
    options_df: pd.DataFrame,
    currency: str = "USD",
) -> go.Figure:
    """Stacked bar chart showing what makes up each cloud option's monthly cost."""
    components = [
        ("compute_capex_monthly", "Server CAPEX (Amortised)", "#0F766E"),
        ("compute_opex_monthly", "Compute / Burst OPEX", "#2563EB"),
        ("storage_monthly", "Storage (CAPEX + OPEX)", "#7C3AED"),
        ("network_monthly", "Network / Interconnect", "#EC4899"),
        ("fixed_and_staff_monthly", "Fixed Facility & Staff", "#D97706"),
        ("overhead_monthly", "Managed / Governance Fee", "#64748B"),
    ]

    fig = go.Figure()
    for col, label, color in components:
        fig.add_trace(
            go.Bar(
                name=label,
                x=options_df["option_name"],
                y=options_df[col],
                marker_color=color,
                hovertemplate=f"<b>%{{x}}</b><br>{label}: $%{{y:,.2f}}<extra></extra>",
            )
        )

    fig.update_layout(
        title="Monthly Cost Component Breakdown",
        barmode="stack",
        xaxis_title="Deployment / Pricing Option",
        yaxis_title=f"Monthly Cost ({currency})",
        template="plotly_white",
        height=440,
        legend=dict(orientation="h", yanchor="bottom", y=-0.35, xanchor="center", x=0.5),
        margin=dict(t=60, b=110, l=60, r=30),
    )
    return fig


def create_breakeven_chart(
    sweep_df: pd.DataFrame,
    breakeven_on_demand_pct: Optional[float],
    breakeven_reserved_3yr_pct: Optional[float],
    selected_utilization_pct: Optional[float] = None,
    currency: str = "USD",
) -> go.Figure:
    """
    Line chart plotting monthly cost vs. utilisation (10%-100%) for:
    Public (On-Demand & 3-Yr Reserved), Private, Hybrid, and Community clouds.
    """
    series = [
        ("Public On-Demand", "#2563EB", "solid"),
        ("Public 3-Yr Reserved", "#60A5FA", "dash"),
        ("Private Cloud", "#0F766E", "solid"),
        ("Hybrid Cloud", "#7C3AED", "solid"),
        ("Community Cloud", "#D97706", "dot"),
    ]

    fig = go.Figure()
    for col, color, dash in series:
        if col not in sweep_df.columns:
            continue
        fig.add_trace(
            go.Scatter(
                x=sweep_df["utilization_pct"],
                y=sweep_df[col],
                mode="lines+markers",
                name=col,
                line=dict(color=color, width=2.5, dash=dash),
                marker=dict(size=5),
                hovertemplate=f"<b>{col}</b><br>Utilisation: %{{x}}%<br>Monthly Cost: $%{{y:,.2f}}<extra></extra>",
            )
        )

    # Mark exact Private vs. Public On-Demand break-even crossover
    if breakeven_on_demand_pct is not None:
        priv_val = float(sweep_df["Private Cloud"].iloc[0])
        fig.add_vline(
            x=breakeven_on_demand_pct,
            line_dash="dot",
            line_color="#0F766E",
            annotation_text=f"Break-even vs On-Demand: {breakeven_on_demand_pct:.1f}%",
            annotation_position="top left",
        )
        fig.add_trace(
            go.Scatter(
                x=[breakeven_on_demand_pct],
                y=[priv_val],
                mode="markers",
                marker=dict(color="#DC2626", size=11, symbol="diamond"),
                name="Break-even (vs On-Demand)",
                hovertemplate="Break-even vs On-Demand: %{x:.1f}%<br>Cost: $%{y:,.2f}<extra></extra>",
            )
        )

    # Highlight the user's current utilisation slider value
    if selected_utilization_pct is not None:
        fig.add_vline(
            x=selected_utilization_pct,
            line_dash="dash",
            line_color="#334155",
            annotation_text=f"Current: {selected_utilization_pct:.0f}%",
            annotation_position="bottom right",
        )

    fig.update_layout(
        title="Private vs. Public Break-Even & Multi-Cloud Sensitivity Analysis",
        xaxis_title="Capacity Utilisation (% of Peak vCPU)",
        yaxis_title=f"Estimated Monthly Cost ({currency})",
        template="plotly_white",
        height=470,
        legend=dict(orientation="h", yanchor="bottom", y=-0.28, xanchor="center", x=0.5),
        margin=dict(t=60, b=100, l=60, r=30),
    )
    return fig


def create_score_comparison_chart(score_result: Dict[str, Any]) -> go.Figure:
    """Horizontal bar chart comparing weighted total scores (0-100) for all 4 cloud models."""
    models: List[str] = list(reversed(score_result["ranking"]))
    scores = [score_result["total_scores"][m] for m in models]
    eligibility = score_result["eligibility"]

    labels = [
        f"{m} (Ineligible)" if not eligibility[m]["eligible"] else m
        for m in models
    ]
    colors = [
        "#CBD5E1" if not eligibility[m]["eligible"] else MODEL_COLORS.get(m, "#64748B")
        for m in models
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=labels,
            x=scores,
            orientation="h",
            marker_color=colors,
            text=[f"{s:.1f} / 100" for s in scores],
            textposition="outside",
            hovertemplate="<b>%{y}</b><br>Weighted Score: %{x:.1f} / 100<extra></extra>",
        )
    )

    fig.update_layout(
        title="Weighted Cloud Model Suitability Scores",
        xaxis_title="Total Weighted Score (0–100)",
        xaxis_range=[0, 112],
        template="plotly_white",
        showlegend=False,
        height=320,
        margin=dict(t=55, b=50, l=150, r=30),
    )
    return fig


def create_weighted_criteria_chart(score_result: Dict[str, Any]) -> go.Figure:
    """Stacked horizontal chart showing each criterion's contribution to the total score."""
    from src.scoring_engine import CRITERIA, CRITERIA_LABELS

    models = list(reversed(score_result["ranking"]))
    contrib = score_result["weighted_contributions"]
    colors = ["#1D4ED8", "#0F766E", "#7C3AED", "#D97706", "#DC2626", "#0891B2"]

    fig = go.Figure()
    for criterion, color in zip(CRITERIA, colors):
        fig.add_trace(
            go.Bar(
                name=CRITERIA_LABELS[criterion],
                y=models,
                x=[contrib[m][criterion] for m in models],
                orientation="h",
                marker_color=color,
                hovertemplate=f"<b>%{{y}}</b><br>{CRITERIA_LABELS[criterion]}: %{{x:.1f}} pts<extra></extra>",
            )
        )

    fig.update_layout(
        title="Score Contribution by Evaluation Criterion",
        barmode="stack",
        xaxis_title="Weighted Points (Total = 100 max)",
        xaxis_range=[0, 105],
        template="plotly_white",
        height=350,
        legend=dict(orientation="h", yanchor="bottom", y=-0.38, xanchor="center", x=0.5),
        margin=dict(t=55, b=105, l=130, r=30),
    )
    return fig
