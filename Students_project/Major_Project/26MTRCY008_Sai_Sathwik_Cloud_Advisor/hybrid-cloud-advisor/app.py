"""
Hybrid Cloud Cost and Placement Advisor - Complete Streamlit Application.

Integrates all project modules into a clean 6-section interface:
    1. Dashboard
    2. Workload Input (Manual Entry + CSV Upload)
    3. Cloud Analysis (Scoring, Eligibility & Top 3 Factors)
    4. Cost Comparison (Public, Private, Hybrid & Community)
    5. Sensitivity Analysis (Utilisation Slider & Break-Even Chart)
    6. Reports (Downloadable Markdown & PDF Reports)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pandas as pd
import streamlit as st

from src.charts import (
    create_breakeven_chart,
    create_cost_breakdown_chart,
    create_cost_comparison_chart,
    create_score_comparison_chart,
    create_weighted_criteria_chart,
)
from src.cost_calculator import calculate_all_costs, calculate_utilization_sweep
from src.data_loader import (
    PROJECT_ROOT,
    VALID_DATA_CLASSIFICATIONS,
    VALID_TRAFFIC_PATTERNS,
    load_pricing_config,
    load_workloads_csv,
)
from src.report_generator import generate_markdown_report, generate_pdf_report
from src.scoring_engine import (
    CLOUD_MODELS,
    CRITERIA,
    CRITERIA_LABELS,
    score_workload,
)

# ---------------------------------------------------------------------------
# Page Setup & Minimal Clean Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Hybrid Cloud Cost & Placement Advisor",
    page_icon="☁️",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .rec-banner {
        background: linear-gradient(135deg, #0f766e 0%, #1d4ed8 100%);
        color: white;
        padding: 1.2rem 1.5rem;
        border-radius: 12px;
        margin-bottom: 1rem;
    }
    .rec-banner h2 { margin: 0; color: white; font-size: 1.55rem; }
    .rec-banner p { margin: 0.35rem 0 0 0; opacity: 0.92; font-size: 0.98rem; }
    .factor-card {
        background-color: #f8fafc;
        border-left: 4px solid #0f766e;
        padding: 0.75rem 1rem;
        border-radius: 6px;
        margin-bottom: 0.6rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _init_state() -> None:
    """Initialise Streamlit session state once per browser session."""
    if "pricing" not in st.session_state:
        st.session_state["pricing"] = load_pricing_config()
    if "workloads_df" not in st.session_state:
        st.session_state["workloads_df"] = load_workloads_csv()
    if "selected_workload_id" not in st.session_state:
        st.session_state["selected_workload_id"] = st.session_state["workloads_df"].iloc[0]["workload_id"]
    if "weights" not in st.session_state:
        st.session_state["weights"] = dict(st.session_state["pricing"]["default_scoring_weights"])
    if "analysis_ready" not in st.session_state:
        st.session_state["analysis_ready"] = True


def _get_active_workload() -> Dict[str, Any]:
    """Return the currently selected workload row as a dictionary."""
    df = st.session_state["workloads_df"]
    wid = st.session_state["selected_workload_id"]
    match = df[df["workload_id"] == wid]
    if match.empty:
        wid = df.iloc[0]["workload_id"]
        st.session_state["selected_workload_id"] = wid
        return df.iloc[0].to_dict()
    return match.iloc[0].to_dict()


def _run_analysis(
    workload: Dict[str, Any],
    weights: Dict[str, float],
    pricing: Dict[str, Any],
    utilization_pct: float | None = None,
    burst_share_override: float | None = None,
    member_orgs_override: int | None = None,
) -> tuple[Dict[str, Any], Dict[str, Any], Dict[str, Any]]:
    """Run cost calculation, scoring, and break-even sweep together."""
    costs = calculate_all_costs(
        workload,
        pricing,
        utilization_pct=utilization_pct,
        burst_share_override=burst_share_override,
        member_orgs_override=member_orgs_override,
    )
    scores = score_workload(workload, weights, costs["model_best_monthly_cost"])
    sweep = calculate_utilization_sweep(
        workload, pricing, member_orgs_override=member_orgs_override
    )
    return costs, scores, sweep


def _format_currency(value: float, currency: str = "USD") -> str:
    return f"${value:,.2f}" if currency == "USD" else f"{currency} {value:,.2f}"


# ---------------------------------------------------------------------------
# App Entry Point
# ---------------------------------------------------------------------------
try:
    _init_state()
except Exception as exc:
    st.error(f"Startup configuration error: {exc}")
    st.stop()

pricing = st.session_state["pricing"]
currency = pricing["metadata"]["currency"]
workloads_df = st.session_state["workloads_df"]

# Sidebar Navigation & Controls
with st.sidebar:
    st.title("☁️ Cloud Advisor")
    st.caption("Hybrid Cloud Cost & Placement")

    section = st.radio(
        "Navigation",
        [
            "Dashboard",
            "Workload Input",
            "Cloud Analysis",
            "Cost Comparison",
            "Sensitivity Analysis",
            "Reports",
        ],
        index=0,
    )

    st.divider()

    # Active workload dropdown synced across all sections
    labels = {
        row["workload_id"]: f"{row['workload_id']} — {row['workload_name']}"
        for _, row in workloads_df.iterrows()
    }
    ids = list(labels.keys())
    current_idx = ids.index(st.session_state["selected_workload_id"]) if st.session_state["selected_workload_id"] in ids else 0
    chosen_id = st.selectbox(
        "Active Workload",
        options=ids,
        index=current_idx,
        format_func=lambda wid: labels[wid],
    )
    st.session_state["selected_workload_id"] = chosen_id

    if st.button("Analyse Workload", type="primary", width="stretch"):
        st.session_state["analysis_ready"] = True
        st.toast(f"Analysed {chosen_id}", icon="✅")

    st.divider()

    # Editable scoring weights (must total 100%)
    with st.expander("Scoring Weights (Total = 100%)"):
        new_weights: Dict[str, float] = {}
        for criterion in CRITERIA:
            new_weights[criterion] = st.number_input(
                CRITERIA_LABELS[criterion],
                min_value=0,
                max_value=100,
                value=int(st.session_state["weights"][criterion]),
                step=5,
                key=f"weight_{criterion}",
            )
        weight_sum = sum(new_weights.values())
        if weight_sum == 100:
            st.success(f"Total: {weight_sum}%")
            st.session_state["weights"] = new_weights
        else:
            st.error(f"Total is {weight_sum}% — must equal 100%.")
        if st.button("Reset Default Weights", width="stretch"):
            st.session_state["weights"] = dict(pricing["default_scoring_weights"])
            st.rerun()

    with st.expander("Pricing Config"):
        st.caption(f"Currency: **{currency}** | File: `config/pricing.json`")
        if st.button("Reload pricing.json", width="stretch"):
            st.session_state["pricing"] = load_pricing_config()
            st.toast("Reloaded config/pricing.json", icon="🔄")
            st.rerun()

# Always ensure weights used are valid (fallback safely if user is mid-edit)
active_weights = st.session_state["weights"]
active_workload = _get_active_workload()
costs, scores, sweep = _run_analysis(active_workload, active_weights, pricing)

# ---------------------------------------------------------------------------
# SECTION 1: Dashboard
# ---------------------------------------------------------------------------
if section == "Dashboard":
    st.title("Hybrid Cloud Cost and Placement Advisor")
    st.caption(
        "Compare Public, Private, Hybrid, and Community cloud deployments using "
        "configurable scoring rules, compliance gates, and real cost models."
    )

    # Portfolio overview across all loaded workloads
    summary_rows = []
    model_counts = {m: 0 for m in CLOUD_MODELS}
    for _, row in workloads_df.iterrows():
        wl = row.to_dict()
        c_res = calculate_all_costs(wl, pricing)
        s_res = score_workload(wl, active_weights, c_res["model_best_monthly_cost"])
        rec_m = s_res["recommended_model"]
        model_counts[rec_m] += 1
        summary_rows.append(
            {
                "ID": wl["workload_id"],
                "Workload": wl["workload_name"],
                "Avg / Peak vCPU": f"{wl['avg_load_vcpu']} / {wl['peak_load_vcpu']}",
                "Data Class": wl["data_classification"],
                "Budget ($/mo)": f"${float(wl['monthly_budget_usd']):,.0f}",
                "Recommended Model": rec_m,
                "Score (/100)": f"{s_res['total_scores'][rec_m]:.1f}",
                "Lowest Cost Option": c_res["cheapest_option"]["option_name"],
                "Lowest Cost ($/mo)": f"${c_res['cheapest_option']['total_monthly_usd']:,.0f}",
            }
        )

    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    kpi1.metric("Loaded Workloads", len(workloads_df))
    kpi2.metric("Public / Hybrid", f"{model_counts['Public Cloud']} / {model_counts['Hybrid Cloud']}")
    kpi3.metric("Private / Community", f"{model_counts['Private Cloud']} / {model_counts['Community Cloud']}")
    kpi4.metric(
        "Active Recommendation",
        scores["recommended_model"],
        f"{scores['total_scores'][scores['recommended_model']]:.1f}/100",
    )

    st.subheader("Portfolio Recommendations Summary")
    st.dataframe(pd.DataFrame(summary_rows), width="stretch", hide_index=True)

    st.subheader(f"Active Workload Highlight: {active_workload['workload_name']}")
    st.markdown(
        f"""
        <div class="rec-banner">
            <h2>Recommended: {scores['recommended_model']} ({scores['total_scores'][scores['recommended_model']]:.1f} / 100)</h2>
            <p>Lowest-cost option: {costs['cheapest_option']['option_name']} at
            {_format_currency(costs['cheapest_option']['total_monthly_usd'], currency)}/month
            &nbsp;|&nbsp; Runner-up: {scores['runner_up']} ({scores['total_scores'][scores['runner_up']]:.1f}/100)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_left, c_right = st.columns(2)
    with c_left:
        st.plotly_chart(create_score_comparison_chart(scores), width="stretch")
    with c_right:
        st.plotly_chart(
            create_cost_comparison_chart(
                costs["options_df"], float(active_workload["monthly_budget_usd"]), currency
            ),
            width="stretch",
        )

# ---------------------------------------------------------------------------
# SECTION 2: Workload Input
# ---------------------------------------------------------------------------
elif section == "Workload Input":
    st.title("Workload Input")
    st.caption("Enter a workload manually or upload a CSV file matching the required schema.")

    tab_manual, tab_csv = st.tabs(["Manual Workload Form", "CSV Upload & Manage"])

    with tab_manual:
        with st.form("manual_workload_form"):
            col1, col2, col3 = st.columns(3)
            with col1:
                wl_id = st.text_input("Workload ID", value=f"WL-{len(workloads_df) + 1:03d}")
                wl_name = st.text_input("Workload Name", value="Custom Web Application")
                org_type = st.text_input("Organisation Type", value="Enterprise")
                avg_load = st.number_input("Average Load (vCPU)", min_value=1, max_value=2000, value=12)
                peak_load = st.number_input("Peak Load (vCPU)", min_value=1, max_value=5000, value=36)
            with col2:
                storage_gb = st.number_input("Storage (GB)", min_value=0, max_value=500000, value=2000, step=100)
                egress_gb = st.number_input("Monthly Egress (GB)", min_value=0, max_value=100000, value=800, step=50)
                data_class = st.selectbox("Data Classification", VALID_DATA_CLASSIFICATIONS, index=1)
                regs = st.text_input("Regulatory Constraints (semicolon-separated)", value="None")
                traffic = st.selectbox("Traffic Pattern", VALID_TRAFFIC_PATTERNS, index=1)
            with col3:
                budget = st.number_input("Monthly Budget (USD)", min_value=100, max_value=500000, value=4500, step=100)
                latency_ms = st.number_input("Max Latency Target (ms)", min_value=1, max_value=2000, value=50)
                lifetime_mo = st.number_input("Expected Lifetime (months)", min_value=1, max_value=120, value=36)
                residency = st.selectbox("Data Residency Required?", ["No", "Yes"], index=0)
                shared_comm = st.selectbox("Shared Community / Consortium Need?", ["No", "Yes"], index=0)

            notes = st.text_input("Notes (optional)", value="")
            submitted = st.form_submit_button("Add & Analyse Workload", type="primary")

        if submitted:
            if peak_load < avg_load:
                st.error("Peak Load (vCPU) must be greater than or equal to Average Load (vCPU).")
            elif not wl_id.strip() or not wl_name.strip():
                st.error("Workload ID and Workload Name are required.")
            else:
                new_row = {
                    "workload_id": wl_id.strip(),
                    "workload_name": wl_name.strip(),
                    "organization_type": org_type.strip() or "Organisation",
                    "avg_load_vcpu": avg_load,
                    "peak_load_vcpu": peak_load,
                    "storage_gb": storage_gb,
                    "monthly_egress_gb": egress_gb,
                    "data_classification": data_class,
                    "regulatory_constraints": regs.strip() or "None",
                    "traffic_pattern": traffic,
                    "monthly_budget_usd": budget,
                    "max_latency_ms": latency_ms,
                    "expected_lifetime_months": lifetime_mo,
                    "data_residency_required": residency,
                    "shared_community_need": shared_comm,
                    "notes": notes.strip(),
                }
                df_updated = st.session_state["workloads_df"]
                # Replace if same ID exists, otherwise append
                df_updated = df_updated[df_updated["workload_id"] != new_row["workload_id"]]
                df_updated = pd.concat([df_updated, pd.DataFrame([new_row])], ignore_index=True)
                st.session_state["workloads_df"] = df_updated
                st.session_state["selected_workload_id"] = new_row["workload_id"]
                st.session_state["analysis_ready"] = True
                st.success(f"Added '{new_row['workload_name']}' ({new_row['workload_id']}). Open Cloud Analysis to view full results.")

    with tab_csv:
        sample_csv_bytes = (PROJECT_ROOT / "data" / "sample_workloads.csv").read_bytes()
        st.download_button(
            "Download Sample CSV Template",
            data=sample_csv_bytes,
            file_name="sample_workloads.csv",
            mime="text/csv",
        )

        uploaded = st.file_uploader("Upload Workloads CSV", type=["csv"])
        if uploaded is not None:
            try:
                uploaded_df = load_workloads_csv(uploaded)
                st.success(f"Validated {len(uploaded_df)} workload(s) from CSV!")
                st.dataframe(uploaded_df, width="stretch", hide_index=True)
                if st.button("Load Uploaded CSV into Advisor", type="primary"):
                    st.session_state["workloads_df"] = uploaded_df
                    st.session_state["selected_workload_id"] = uploaded_df.iloc[0]["workload_id"]
                    st.success("Uploaded workloads are now active!")
                    st.rerun()
            except Exception as exc:
                st.error(f"CSV validation failed: {exc}")

        if st.button("Restore 6 Default Sample Workloads"):
            st.session_state["workloads_df"] = load_workloads_csv()
            st.session_state["selected_workload_id"] = st.session_state["workloads_df"].iloc[0]["workload_id"]
            st.rerun()

    st.subheader("Currently Loaded Workloads")
    st.dataframe(st.session_state["workloads_df"], width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# SECTION 3: Cloud Analysis
# ---------------------------------------------------------------------------
elif section == "Cloud Analysis":
    st.title("Cloud Analysis & Recommendation")
    st.caption(f"Analysing **{active_workload['workload_id']} — {active_workload['workload_name']}**")

    st.markdown(
        f"""
        <div class="rec-banner">
            <h2>Recommended Model: {scores['recommended_model']}</h2>
            <p>Weighted Suitability Score: <strong>{scores['total_scores'][scores['recommended_model']]:.1f} / 100</strong>
            &nbsp;|&nbsp; Runner-Up: {scores['runner_up']} ({scores['total_scores'][scores['runner_up']]:.1f} / 100)</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.info(scores["justification"])

    st.subheader("Top Three Factors Behind This Recommendation")
    for idx, factor in enumerate(scores["top_three_factors"], start=1):
        st.markdown(
            f'<div class="factor-card"><strong>#{idx} {factor["explanation"]}</strong></div>',
            unsafe_allow_html=True,
        )

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(create_score_comparison_chart(scores), width="stretch")
    with c2:
        st.plotly_chart(create_weighted_criteria_chart(scores), width="stretch")

    st.subheader("Mandatory Compliance & Security Eligibility Checks")
    elig_rows = [
        {
            "Cloud Model": model,
            "Status": scores["eligibility"][model]["status"],
            "Weighted Score (/100)": scores["total_scores"][model],
            "Policy Check Explanation": scores["eligibility"][model]["reason"],
        }
        for model in scores["ranking"]
    ]
    st.dataframe(pd.DataFrame(elig_rows), width="stretch", hide_index=True)

    st.subheader("Detailed Criterion Scores (Raw 0–100 & Configured Weights)")
    crit_rows = []
    for c in CRITERIA:
        row = {
            "Criterion": CRITERIA_LABELS[c],
            "Weight (%)": active_weights[c],
        }
        for model in CLOUD_MODELS:
            row[model] = round(scores["raw_scores"][c][model], 1)
        crit_rows.append(row)
    st.dataframe(pd.DataFrame(crit_rows), width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# SECTION 4: Cost Comparison
# ---------------------------------------------------------------------------
elif section == "Cost Comparison":
    st.title("Cloud Cost Comparison")
    st.caption(
        f"All costs computed dynamically from `config/pricing.json` ({currency}) for "
        f"**{active_workload['workload_name']}**."
    )

    cheapest = costs["cheapest_option"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Monthly Budget", _format_currency(float(active_workload["monthly_budget_usd"]), currency))
    m2.metric("Lowest-Cost Option", cheapest["option_name"].replace("Cloud ", ""))
    m3.metric("Lowest Monthly Cost", _format_currency(cheapest["total_monthly_usd"], currency))
    m4.metric(
        f"Lifetime TCO ({active_workload['expected_lifetime_months']} mo)",
        _format_currency(cheapest["lifetime_tco_usd"], currency),
    )

    st.plotly_chart(
        create_cost_comparison_chart(
            costs["options_df"], float(active_workload["monthly_budget_usd"]), currency
        ),
        width="stretch",
    )

    st.plotly_chart(
        create_cost_breakdown_chart(costs["options_df"], currency),
        width="stretch",
    )

    st.subheader("Detailed Monthly & Lifetime Cost Table")
    display_df = costs["options_df"][
        [
            "option_name",
            "cloud_model",
            "compute_capex_monthly",
            "compute_opex_monthly",
            "storage_monthly",
            "network_monthly",
            "fixed_and_staff_monthly",
            "overhead_monthly",
            "total_monthly_usd",
            "lifetime_tco_usd",
            "within_budget",
        ]
    ].rename(
        columns={
            "option_name": "Option",
            "cloud_model": "Model",
            "compute_capex_monthly": "Server CAPEX",
            "compute_opex_monthly": "Compute/Burst OPEX",
            "storage_monthly": "Storage",
            "network_monthly": "Network/Link",
            "fixed_and_staff_monthly": "Facility & Staff",
            "overhead_monthly": "Overhead/Gov",
            "total_monthly_usd": "Total / Month",
            "lifetime_tco_usd": "Lifetime TCO",
            "within_budget": "Within Budget",
        }
    )
    st.dataframe(display_df, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# SECTION 5: Sensitivity Analysis
# ---------------------------------------------------------------------------
elif section == "Sensitivity Analysis":
    st.title("Sensitivity & Break-Even Analysis")
    st.caption(
        "Adjust utilisation, hybrid burst duration, and community consortium size "
        "to see how cloud costs and recommendations change in real time."
    )

    s1, s2, s3 = st.columns(3)
    with s1:
        util_pct = st.slider(
            "Capacity Utilisation (% of Peak vCPU)",
            min_value=10,
            max_value=100,
            value=min(100, max(10, round(float(active_workload["avg_load_vcpu"]) / float(active_workload["peak_load_vcpu"]) * 100))),
            step=5,
        )
    with s2:
        burst_share = st.slider(
            "Hybrid Burst Share (% of Month)",
            min_value=5,
            max_value=100,
            value=int(pricing["hybrid_cloud"]["default_burst_share_of_month"] * 100),
            step=5,
        ) / 100.0
    with s3:
        comm_orgs = st.slider(
            "Community Cloud Member Organisations",
            min_value=2,
            max_value=15,
            value=int(pricing["community_cloud"]["default_member_organizations"]),
            step=1,
        )

    sens_costs, sens_scores, sens_sweep = _run_analysis(
        active_workload,
        active_weights,
        pricing,
        utilization_pct=float(util_pct),
        burst_share_override=burst_share,
        member_orgs_override=comm_orgs,
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Simulated Load", f"{sens_costs['options'][0]['effective_vcpu']} vCPU")
    k2.metric("Cheapest at This Load", sens_costs["cheapest_option"]["option_name"].replace("Cloud ", ""))
    k3.metric("Recommended Model", sens_scores["recommended_model"])
    be_label = (
        f"{sens_sweep['breakeven_on_demand_pct']:.1f}%"
        if sens_sweep["breakeven_on_demand_pct"] is not None
        else "Never (>100%)"
    )
    k4.metric("Private vs On-Demand Break-Even", be_label)

    st.plotly_chart(
        create_breakeven_chart(
            sens_sweep["sweep_df"],
            sens_sweep["breakeven_on_demand_pct"],
            sens_sweep["breakeven_reserved_3yr_pct"],
            selected_utilization_pct=float(util_pct),
            currency=currency,
        ),
        width="stretch",
    )

    st.subheader("How Recommendations Shift Across Utilisation Levels")
    shift_rows = []
    for u in [25, 50, 75, 95]:
        u_costs, u_scores, _ = _run_analysis(
            active_workload,
            active_weights,
            pricing,
            utilization_pct=float(u),
            burst_share_override=burst_share,
            member_orgs_override=comm_orgs,
        )
        shift_rows.append(
            {
                "Utilisation": f"{u}%",
                "Effective vCPU": u_costs["options"][0]["effective_vcpu"],
                "Public On-Demand": f"${u_costs['options'][0]['total_monthly_usd']:,.0f}",
                "Private Cloud": f"${u_costs['options'][3]['total_monthly_usd']:,.0f}",
                "Hybrid Cloud": f"${u_costs['options'][4]['total_monthly_usd']:,.0f}",
                "Community Cloud": f"${u_costs['options'][5]['total_monthly_usd']:,.0f}",
                "Cheapest Option": u_costs["cheapest_option"]["option_name"],
                "Recommended Model": u_scores["recommended_model"],
            }
        )
    st.dataframe(pd.DataFrame(shift_rows), width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# SECTION 6: Reports
# ---------------------------------------------------------------------------
elif section == "Reports":
    st.title("Assessment Reports")
    st.caption(
        f"Export a full decision report for **{active_workload['workload_id']} — "
        f"{active_workload['workload_name']}** in Markdown or PDF format."
    )

    md_report = generate_markdown_report(
        active_workload, scores, costs, pricing, sweep["breakeven_on_demand_pct"]
    )
    pdf_bytes = generate_pdf_report(
        active_workload, scores, costs, pricing, sweep["breakeven_on_demand_pct"]
    )

    safe_id = str(active_workload["workload_id"]).replace(" ", "_")
    d1, d2, d3 = st.columns(3)
    with d1:
        st.download_button(
            "Download Markdown Report (.md)",
            data=md_report,
            file_name=f"{safe_id}_cloud_report.md",
            mime="text/markdown",
            type="primary",
            width="stretch",
        )
    with d2:
        st.download_button(
            "Download PDF Report (.pdf)",
            data=pdf_bytes,
            file_name=f"{safe_id}_cloud_report.pdf",
            mime="application/pdf",
            width="stretch",
        )
    with d3:
        if st.button("Save Both to reports/ Folder", width="stretch"):
            out_dir = Path(PROJECT_ROOT) / "reports"
            out_dir.mkdir(exist_ok=True)
            (out_dir / f"{safe_id}_cloud_report.md").write_text(md_report, encoding="utf-8")
            (out_dir / f"{safe_id}_cloud_report.pdf").write_bytes(pdf_bytes)
            st.success(f"Saved reports to `{out_dir}`")

    st.divider()
    st.subheader("Report Preview")
    st.markdown(md_report)
