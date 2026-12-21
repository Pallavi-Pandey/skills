"""
Module 6 - Report Generation (Markdown and PDF).

Produces downloadable assessment reports containing:
    - Workload specification summary
    - Recommended cloud model and runner-up
    - Mandatory compliance/security eligibility status
    - Weighted scoring breakdown across all 4 cloud models
    - Top 3 factors driving the recommendation
    - Cost comparison table (monthly, lifetime TCO, budget delta)
    - Written justification and pricing assumption snapshot
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from fpdf import FPDF

from src.scoring_engine import CLOUD_MODELS, CRITERIA, CRITERIA_LABELS


def _pdf_safe(text: Any) -> str:
    """Sanitise text for core Helvetica/Latin-1 PDF fonts to prevent encoding errors."""
    replacements = {
        "\u2013": "-",
        "\u2014": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u2192": "->",
        "\u2264": "<=",
        "\u2265": ">=",
        "**": "",
    }
    clean = str(text)
    for src, dst in replacements.items():
        clean = clean.replace(src, dst)
    return clean.encode("latin-1", "replace").decode("latin-1")


def generate_markdown_report(
    workload: Dict[str, Any],
    score_result: Dict[str, Any],
    cost_result: Dict[str, Any],
    pricing: Dict[str, Any],
    breakeven_on_demand_pct: float | None = None,
) -> str:
    """Build a complete, readable Markdown assessment report."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    currency = pricing["metadata"]["currency"]
    rec = score_result["recommended_model"]
    rec_score = score_result["total_scores"][rec]

    lines = [
        "# Hybrid Cloud Cost and Placement Advisor — Assessment Report",
        "",
        f"**Generated:** {timestamp}  ",
        f"**Workload ID:** {workload.get('workload_id', 'CUSTOM')}  ",
        f"**Workload Name:** {workload.get('workload_name', 'Custom Workload')}  ",
        f"**Organisation Type:** {workload.get('organization_type', 'N/A')}",
        "",
        "---",
        "",
        "## 1. Executive Recommendation",
        "",
        f"- **Recommended Cloud Model:** **{rec}** (Score: **{rec_score:.1f} / 100**)",
        f"- **Runner-Up:** {score_result['runner_up']} "
        f"({score_result['total_scores'][score_result['runner_up']]:.1f} / 100)",
        f"- **Lowest-Cost Pricing Option:** {cost_result['cheapest_option']['option_name']} "
        f"(${cost_result['cheapest_option']['total_monthly_usd']:,.2f}/month)",
    ]
    if breakeven_on_demand_pct is not None:
        lines.append(
            f"- **Private vs. Public On-Demand Break-Even:** {breakeven_on_demand_pct:.1f}% utilisation"
        )
    else:
        lines.append(
            "- **Private vs. Public On-Demand Break-Even:** Not reached within 10%–100% utilisation"
        )

    lines.extend(
        [
            "",
            "### Written Justification",
            "",
            score_result["justification"],
            "",
            "---",
            "",
            "## 2. Workload Profile",
            "",
            "| Attribute | Value |",
            "| :--- | :--- |",
            f"| Average Load | {workload.get('avg_load_vcpu')} vCPU |",
            f"| Peak Load | {workload.get('peak_load_vcpu')} vCPU |",
            f"| Storage | {float(workload.get('storage_gb', 0)):,.0f} GB |",
            f"| Monthly Egress | {float(workload.get('monthly_egress_gb', 0)):,.0f} GB |",
            f"| Data Classification | {workload.get('data_classification')} |",
            f"| Regulatory Constraints | {workload.get('regulatory_constraints', 'None')} |",
            f"| Data Residency Required | {workload.get('data_residency_required', 'No')} |",
            f"| Shared Community Need | {workload.get('shared_community_need', 'No')} |",
            f"| Traffic Pattern | {workload.get('traffic_pattern')} |",
            f"| Max Latency Target | {workload.get('max_latency_ms')} ms |",
            f"| Monthly Budget | ${float(workload.get('monthly_budget_usd', 0)):,.2f} {currency} |",
            f"| Expected Lifetime | {workload.get('expected_lifetime_months')} months |",
            "",
            "---",
            "",
            "## 3. Top Three Recommendation Factors",
            "",
        ]
    )

    for idx, factor in enumerate(score_result["top_three_factors"], start=1):
        lines.append(f"{idx}. {factor['explanation']}")

    lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Cloud Model Scores & Eligibility",
            "",
            "| Cloud Model | Status | Weighted Score (/100) | Policy Check Notes |",
            "| :--- | :--- | ---: | :--- |",
        ]
    )
    for model in score_result["ranking"]:
        elig = score_result["eligibility"][model]
        lines.append(
            f"| {model} | {elig['status']} | {score_result['total_scores'][model]:.1f} | {elig['reason']} |"
        )

    lines.extend(
        [
            "",
            "### Criterion Weight Breakdown (Raw 0–100 Scores)",
            "",
            "| Criterion | Weight | Public | Private | Hybrid | Community |",
            "| :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for c in CRITERIA:
        w = score_result["weights_used"][c]
        raw = score_result["raw_scores"][c]
        lines.append(
            f"| {CRITERIA_LABELS[c]} | {w:.0f}% | {raw['Public Cloud']:.0f} | "
            f"{raw['Private Cloud']:.0f} | {raw['Hybrid Cloud']:.0f} | {raw['Community Cloud']:.0f} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            f"## 5. Cost Comparison ({currency})",
            "",
            "| Option | Monthly Cost | Lifetime TCO | Budget Delta | Within Budget |",
            "| :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    for _, row in cost_result["options_df"].iterrows():
        status = "Yes" if row["within_budget"] else "Over Budget"
        lines.append(
            f"| {row['option_name']} | ${row['total_monthly_usd']:,.2f} | "
            f"${row['lifetime_tco_usd']:,.2f} | ${row['budget_delta_usd']:,.2f} | {status} |"
        )

    lines.extend(
        [
            "",
            "---",
            "",
            "## 6. Key Pricing Assumptions Snapshot",
            "",
            f"- **Public On-Demand Rate:** ${pricing['public_cloud']['on_demand_per_vcpu_hour']:.3f}/vCPU-hr "
            f"(1-yr discount: {pricing['public_cloud']['reserved_1yr_discount']*100:.0f}%, "
            f"3-yr discount: {pricing['public_cloud']['reserved_3yr_discount']*100:.0f}%)",
            f"- **Private CAPEX Amortisation:** ${pricing['private_cloud']['server_capex_per_vcpu']:,.0f}/vCPU "
            f"over {pricing['private_cloud']['amortisation_months']} months "
            f"(buffer: {pricing['private_cloud']['capacity_buffer_pct']*100:.0f}%)",
            f"- **Hybrid Interconnect:** ${pricing['hybrid_cloud']['interconnect_monthly_fee']:,.0f}/mo "
            f"(burst share: {pricing['hybrid_cloud']['default_burst_share_of_month']*100:.0f}% of month)",
            f"- **Community Consortium Size:** {pricing['community_cloud']['default_member_organizations']} member organisations "
            f"(governance surcharge: {pricing['community_cloud']['governance_surcharge_pct']*100:.0f}%)",
            "",
            "*Note: Estimates are generated from editable assumptions in `config/pricing.json` for educational decision support.*",
        ]
    )

    return "\n".join(lines)


def generate_pdf_report(
    workload: Dict[str, Any],
    score_result: Dict[str, Any],
    cost_result: Dict[str, Any],
    pricing: Dict[str, Any],
    breakeven_on_demand_pct: float | None = None,
) -> bytes:
    """Generate a clean, formatted PDF report and return raw PDF bytes."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    currency = pricing["metadata"]["currency"]
    rec = score_result["recommended_model"]
    rec_score = score_result["total_scores"][rec]

    # Header banner
    pdf.set_fill_color(15, 118, 110)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 12, "Hybrid Cloud Cost and Placement Advisor", new_x="LMARGIN", new_y="NEXT", fill=True, align="C")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0,
        7,
        _pdf_safe(
            f"Assessment Report  |  {workload.get('workload_id', 'CUSTOM')} - "
            f"{workload.get('workload_name', 'Custom Workload')}  |  "
            f"{datetime.now().strftime('%Y-%m-%d %H:%M')}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
        fill=True,
        align="C",
    )
    pdf.ln(5)

    def section_heading(title: str) -> None:
        pdf.set_text_color(15, 118, 110)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 8, _pdf_safe(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_draw_color(203, 213, 225)
        pdf.line(10, pdf.get_y(), 200, pdf.get_y())
        pdf.ln(2)
        pdf.set_text_color(30, 41, 59)
        pdf.set_font("Helvetica", "", 9.5)

    # 1. Recommendation summary
    section_heading("1. Executive Recommendation")
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 7, _pdf_safe(f"Recommended Cloud Model: {rec}  (Score: {rec_score:.1f} / 100)"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9.5)
    be_text = (
        f"{breakeven_on_demand_pct:.1f}% utilisation"
        if breakeven_on_demand_pct is not None
        else "Not reached within 10%-100% utilisation"
    )
    pdf.cell(
        0,
        6,
        _pdf_safe(
            f"Runner-Up: {score_result['runner_up']} ({score_result['total_scores'][score_result['runner_up']]:.1f}/100)  |  "
            f"Cheapest: {cost_result['cheapest_option']['option_name']} "
            f"(${cost_result['cheapest_option']['total_monthly_usd']:,.2f}/mo)"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.cell(0, 6, _pdf_safe(f"Private vs Public On-Demand Break-Even: {be_text}"), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.multi_cell(0, 5.5, _pdf_safe(score_result["justification"]))
    pdf.ln(3)

    # 2. Workload Profile (2-column compact table)
    section_heading("2. Workload Profile")
    profile_pairs = [
        ("Workload ID", str(workload.get("workload_id", "CUSTOM"))),
        ("Organisation Type", str(workload.get("organization_type", "N/A"))),
        ("Avg / Peak Load", f"{workload.get('avg_load_vcpu')} / {workload.get('peak_load_vcpu')} vCPU"),
        ("Storage / Egress", f"{float(workload.get('storage_gb', 0)):,.0f} GB / {float(workload.get('monthly_egress_gb', 0)):,.0f} GB"),
        ("Data Classification", str(workload.get("data_classification"))),
        ("Regulations", str(workload.get("regulatory_constraints", "None"))),
        ("Data Residency", str(workload.get("data_residency_required", "No"))),
        ("Shared Community", str(workload.get("shared_community_need", "No"))),
        ("Traffic Pattern", str(workload.get("traffic_pattern"))),
        ("Max Latency", f"{workload.get('max_latency_ms')} ms"),
        ("Monthly Budget", f"${float(workload.get('monthly_budget_usd', 0)):,.2f} {currency}"),
        ("Expected Lifetime", f"{workload.get('expected_lifetime_months')} months"),
    ]
    for i in range(0, len(profile_pairs), 2):
        k1, v1 = profile_pairs[i]
        k2, v2 = profile_pairs[i + 1]
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(35, 6, _pdf_safe(k1 + ":"), border=1)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(60, 6, _pdf_safe(v1), border=1)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(35, 6, _pdf_safe(k2 + ":"), border=1)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.cell(60, 6, _pdf_safe(v2), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # 3. Top 3 Factors
    section_heading("3. Top Three Recommendation Factors")
    for idx, factor in enumerate(score_result["top_three_factors"], start=1):
        pdf.multi_cell(0, 5.5, _pdf_safe(f"{idx}. {factor['explanation']}"))
        pdf.ln(1)
    pdf.ln(2)

    # 4. Scores & Eligibility
    section_heading("4. Cloud Model Scores and Eligibility")
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(42, 7, "Cloud Model", border=1, fill=True)
    pdf.cell(24, 7, "Status", border=1, fill=True, align="C")
    pdf.cell(24, 7, "Score", border=1, fill=True, align="C")
    pdf.cell(100, 7, "Eligibility Notes", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    for model in score_result["ranking"]:
        elig = score_result["eligibility"][model]
        note = elig["reason"][:75] + ("..." if len(elig["reason"]) > 75 else "")
        pdf.cell(42, 6.5, _pdf_safe(model), border=1)
        pdf.cell(24, 6.5, _pdf_safe(elig["status"]), border=1, align="C")
        pdf.cell(24, 6.5, _pdf_safe(f"{score_result['total_scores'][model]:.1f}/100"), border=1, align="C")
        pdf.cell(100, 6.5, _pdf_safe(note), border=1, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # 5. Cost Comparison
    section_heading(f"5. Cost Comparison ({currency})")
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.cell(62, 7, "Pricing Option", border=1, fill=True)
    pdf.cell(32, 7, "Monthly Cost", border=1, fill=True, align="R")
    pdf.cell(34, 7, "Lifetime TCO", border=1, fill=True, align="R")
    pdf.cell(32, 7, "Budget Delta", border=1, fill=True, align="R")
    pdf.cell(30, 7, "Budget Fit", border=1, fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8.5)
    for _, row in cost_result["options_df"].iterrows():
        fit = "Within Budget" if row["within_budget"] else "Over Budget"
        pdf.cell(62, 6.5, _pdf_safe(row["option_name"]), border=1)
        pdf.cell(32, 6.5, _pdf_safe(f"${row['total_monthly_usd']:,.2f}"), border=1, align="R")
        pdf.cell(34, 6.5, _pdf_safe(f"${row['lifetime_tco_usd']:,.2f}"), border=1, align="R")
        pdf.cell(32, 6.5, _pdf_safe(f"${row['budget_delta_usd']:,.2f}"), border=1, align="R")
        pdf.cell(30, 6.5, _pdf_safe(fit), border=1, align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(5)
    pdf.set_text_color(100, 116, 139)
    pdf.set_font("Helvetica", "I", 8)
    pdf.multi_cell(
        0,
        4.5,
        _pdf_safe(
            "Note: Figures are generated from editable assumptions in config/pricing.json "
            "for educational decision support and do not replace vendor quotes or legal compliance reviews."
        ),
    )

    return bytes(pdf.output())


if __name__ == "__main__":
    # Standalone self-test for Module 6
    from pathlib import Path
    from src.cost_calculator import calculate_all_costs, calculate_utilization_sweep
    from src.data_loader import PROJECT_ROOT, load_pricing_config, load_workloads_csv
    from src.scoring_engine import score_workload

    cfg = load_pricing_config()
    wl = load_workloads_csv().iloc[0].to_dict()
    costs = calculate_all_costs(wl, cfg)
    scores = score_workload(wl, cfg["default_scoring_weights"], costs["model_best_monthly_cost"])
    sweep = calculate_utilization_sweep(wl, cfg)

    md = generate_markdown_report(wl, scores, costs, cfg, sweep["breakeven_on_demand_pct"])
    pdf_bytes = generate_pdf_report(wl, scores, costs, cfg, sweep["breakeven_on_demand_pct"])

    out_dir = Path(PROJECT_ROOT) / "reports"
    out_dir.mkdir(exist_ok=True)
    assert len(md) > 500
    assert pdf_bytes.startswith(b"%PDF")
    print(f"[OK] Markdown report generated ({len(md)} chars)")
    print(f"[OK] PDF report generated ({len(pdf_bytes)} bytes, valid %PDF header)")
    print("Module 6 self-test passed successfully!")
