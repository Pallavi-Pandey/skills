"""
Module 3 - Cloud Cost Calculation Engine.

Calculates monthly and lifetime deployment costs for all four cloud models:
    1. Public Cloud (On-Demand, 1-Year Reserved, and 3-Year Reserved)
    2. Private Cloud (CAPEX amortisation + fixed/variable OPEX + staff allocation)
    3. Hybrid Cloud (Private base capacity + Public cloud bursting + interconnect)
    4. Community Cloud (Shared fixed/staff OPEX + dedicated capacity + governance)

IMPORTANT: Every pricing assumption is read from config/pricing.json.
No pricing rates are hard-coded inside this module.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

import pandas as pd


def _billable_egress_gb(monthly_egress_gb: float, free_egress_gb: float) -> float:
    """Return egress volume above the monthly free tier."""
    return max(0.0, float(monthly_egress_gb) - float(free_egress_gb))


def calculate_public_cloud_cost(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    pricing_tier: str = "on_demand",
    utilization_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate Public Cloud monthly cost for On-Demand, 1-Yr Reserved, or 3-Yr Reserved.

    If utilization_pct (1-100) is supplied, compute load is derived from
    peak_load_vcpu * (utilization_pct / 100) for sensitivity analysis.
    """
    hours = float(pricing["metadata"]["hours_per_month"])
    pub = pricing["public_cloud"]

    avg_load = float(workload["avg_load_vcpu"])
    peak_load = max(float(workload["peak_load_vcpu"]), avg_load)
    effective_vcpu = (
        peak_load * (float(utilization_pct) / 100.0)
        if utilization_pct is not None
        else avg_load
    )

    on_demand_rate = float(pub["on_demand_per_vcpu_hour"])
    if pricing_tier == "reserved_1yr":
        discount = float(pub["reserved_1yr_discount"])
        label = "Public Cloud (1-Yr Reserved)"
    elif pricing_tier == "reserved_3yr":
        discount = float(pub["reserved_3yr_discount"])
        label = "Public Cloud (3-Yr Reserved)"
    else:
        discount = 0.0
        label = "Public Cloud (On-Demand)"

    # Reserved pricing commits capacity (modeled on avg/effective baseline),
    # discounting the hourly compute rate by the configured percentage.
    compute_cost = effective_vcpu * hours * on_demand_rate * (1.0 - discount)
    storage_cost = float(workload["storage_gb"]) * float(pub["storage_per_gb_month"])
    billable_egress = _billable_egress_gb(
        float(workload["monthly_egress_gb"]), float(pub["free_egress_gb_month"])
    )
    network_cost = billable_egress * float(pub["egress_per_gb"])
    subtotal = compute_cost + storage_cost + network_cost
    overhead_cost = subtotal * float(pub["managed_ops_overhead_pct"])
    total_monthly = subtotal + overhead_cost

    lifetime_months = float(workload["expected_lifetime_months"])
    budget = float(workload["monthly_budget_usd"])

    return {
        "option_name": label,
        "cloud_model": "Public Cloud",
        "pricing_tier": pricing_tier,
        "effective_vcpu": round(effective_vcpu, 2),
        "compute_capex_monthly": 0.0,
        "compute_opex_monthly": round(compute_cost, 2),
        "storage_monthly": round(storage_cost, 2),
        "network_monthly": round(network_cost, 2),
        "fixed_and_staff_monthly": 0.0,
        "overhead_monthly": round(overhead_cost, 2),
        "total_monthly_usd": round(total_monthly, 2),
        "lifetime_tco_usd": round(total_monthly * lifetime_months, 2),
        "within_budget": total_monthly <= budget,
        "budget_delta_usd": round(budget - total_monthly, 2),
    }


def calculate_private_cloud_cost(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    utilization_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate Private Cloud monthly cost using CAPEX amortisation and OPEX.

    Private hardware must be provisioned for peak demand plus capacity buffer,
    so its monthly cost stays largely fixed regardless of current utilisation.
    """
    priv = pricing["private_cloud"]
    avg_load = float(workload["avg_load_vcpu"])
    peak_load = max(float(workload["peak_load_vcpu"]), avg_load)
    buffer_pct = float(priv["capacity_buffer_pct"])
    amort_months = max(float(priv["amortisation_months"]), 1.0)
    storage_gb = float(workload["storage_gb"])

    provisioned_vcpu = math.ceil(peak_load * (1.0 + buffer_pct))
    effective_vcpu = (
        peak_load * (float(utilization_pct) / 100.0)
        if utilization_pct is not None
        else avg_load
    )

    # Monthly CAPEX amortisation
    server_capex_monthly = (provisioned_vcpu * float(priv["server_capex_per_vcpu"])) / amort_months
    storage_capex_monthly = (storage_gb * float(priv["storage_capex_per_gb"])) / amort_months

    # Monthly OPEX (fixed rack/facility + admin staff + per-vCPU/per-GB running cost)
    fixed_opex = float(priv["opex_monthly_fixed"])
    staff_cost = float(priv["monthly_staff_allocation"])
    variable_compute_opex = provisioned_vcpu * float(priv["opex_per_vcpu_month"])
    storage_opex_monthly = storage_gb * float(priv["storage_opex_per_gb_month"])

    total_monthly = (
        server_capex_monthly
        + storage_capex_monthly
        + fixed_opex
        + staff_cost
        + variable_compute_opex
        + storage_opex_monthly
    )
    lifetime_months = float(workload["expected_lifetime_months"])
    budget = float(workload["monthly_budget_usd"])

    return {
        "option_name": "Private Cloud",
        "cloud_model": "Private Cloud",
        "pricing_tier": "dedicated_capex_opex",
        "provisioned_vcpu": provisioned_vcpu,
        "effective_vcpu": round(effective_vcpu, 2),
        "compute_capex_monthly": round(server_capex_monthly, 2),
        "compute_opex_monthly": round(variable_compute_opex, 2),
        "storage_monthly": round(storage_capex_monthly + storage_opex_monthly, 2),
        "network_monthly": 0.0,
        "fixed_and_staff_monthly": round(fixed_opex + staff_cost, 2),
        "overhead_monthly": 0.0,
        "total_monthly_usd": round(total_monthly, 2),
        "lifetime_tco_usd": round(total_monthly * lifetime_months, 2),
        "within_budget": total_monthly <= budget,
        "budget_delta_usd": round(budget - total_monthly, 2),
    }


def calculate_hybrid_cloud_cost(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    utilization_pct: Optional[float] = None,
    burst_share_override: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate Hybrid Cloud cost: Private base capacity + Public cloud bursting.

    Private base covers average steady load (times configured fraction).
    Spikes above private base burst onto Public Cloud for burst_share_of_month.
    """
    hours = float(pricing["metadata"]["hours_per_month"])
    pub = pricing["public_cloud"]
    priv = pricing["private_cloud"]
    hyb = pricing["hybrid_cloud"]

    avg_load = float(workload["avg_load_vcpu"])
    peak_load = max(float(workload["peak_load_vcpu"]), avg_load)
    storage_gb = float(workload["storage_gb"])
    egress_gb = float(workload["monthly_egress_gb"])

    # Private base covers avg_load * configured fraction (at least 1 vCPU)
    base_fraction = float(hyb["private_base_fraction_of_avg"])
    private_base_vcpu = max(1, math.ceil(avg_load * base_fraction))
    buffer_pct = float(priv["capacity_buffer_pct"])
    provisioned_base_vcpu = math.ceil(private_base_vcpu * (1.0 + buffer_pct * 0.5))
    amort_months = max(float(priv["amortisation_months"]), 1.0)

    # Burst load above private base
    if utilization_pct is not None:
        current_demand = peak_load * (float(utilization_pct) / 100.0)
        burst_vcpu = max(0.0, current_demand - private_base_vcpu)
        effective_burst_hours = (
            hours * float(burst_share_override)
            if burst_share_override is not None
            else hours
        )
    else:
        current_demand = avg_load
        burst_vcpu = max(0.0, peak_load - private_base_vcpu)
        burst_share = (
            float(burst_share_override)
            if burst_share_override is not None
            else float(hyb["default_burst_share_of_month"])
        )
        effective_burst_hours = hours * burst_share

    # Burst pricing mode from pricing.json
    burst_mode = str(hyb.get("burst_pricing_mode", "on_demand")).lower()
    on_demand_rate = float(pub["on_demand_per_vcpu_hour"])
    if burst_mode == "reserved_1yr":
        burst_rate = on_demand_rate * (1.0 - float(pub["reserved_1yr_discount"]))
    elif burst_mode == "reserved_3yr":
        burst_rate = on_demand_rate * (1.0 - float(pub["reserved_3yr_discount"]))
    else:
        burst_rate = on_demand_rate

    # Private tier costs (smaller footprint => lower fixed/staff share than full private)
    private_capex_monthly = (
        provisioned_base_vcpu * float(priv["server_capex_per_vcpu"])
    ) / amort_months
    private_compute_opex = provisioned_base_vcpu * float(priv["opex_per_vcpu_month"])
    private_fixed_and_staff = (
        float(priv["opex_monthly_fixed"]) * float(hyb["private_fixed_opex_share"])
        + float(priv["monthly_staff_allocation"])
        * float(hyb["private_staff_allocation_share"])
    )

    # Storage split: sensitive core on Private, burst/analytics cache on Public
    priv_storage_share = float(hyb["private_storage_share"])
    priv_storage_gb = storage_gb * priv_storage_share
    pub_storage_gb = storage_gb * (1.0 - priv_storage_share)

    private_storage_monthly = priv_storage_gb * (
        float(priv["storage_capex_per_gb"]) / amort_months
        + float(priv["storage_opex_per_gb_month"])
    )
    public_storage_monthly = pub_storage_gb * float(pub["storage_per_gb_month"])

    # Public burst compute + interconnect + sync/egress
    public_burst_compute = burst_vcpu * effective_burst_hours * burst_rate
    interconnect_fee = float(hyb["interconnect_monthly_fee"])
    sync_cost = egress_gb * float(hyb["data_sync_per_gb"])
    public_egress_cost = (
        _billable_egress_gb(egress_gb * 0.5, float(pub["free_egress_gb_month"]))
        * float(pub["egress_per_gb"])
    )
    network_total = interconnect_fee + sync_cost + public_egress_cost

    total_monthly = (
        private_capex_monthly
        + private_compute_opex
        + private_fixed_and_staff
        + public_burst_compute
        + private_storage_monthly
        + public_storage_monthly
        + network_total
    )
    lifetime_months = float(workload["expected_lifetime_months"])
    budget = float(workload["monthly_budget_usd"])

    return {
        "option_name": "Hybrid Cloud",
        "cloud_model": "Hybrid Cloud",
        "pricing_tier": f"private_base_{private_base_vcpu}vcpu_plus_burst",
        "private_base_vcpu": private_base_vcpu,
        "burst_vcpu": round(burst_vcpu, 2),
        "effective_vcpu": round(current_demand, 2),
        "compute_capex_monthly": round(private_capex_monthly, 2),
        "compute_opex_monthly": round(private_compute_opex + public_burst_compute, 2),
        "storage_monthly": round(private_storage_monthly + public_storage_monthly, 2),
        "network_monthly": round(network_total, 2),
        "fixed_and_staff_monthly": round(private_fixed_and_staff, 2),
        "overhead_monthly": 0.0,
        "total_monthly_usd": round(total_monthly, 2),
        "lifetime_tco_usd": round(total_monthly * lifetime_months, 2),
        "within_budget": total_monthly <= budget,
        "budget_delta_usd": round(budget - total_monthly, 2),
    }


def calculate_community_cloud_cost(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    member_orgs_override: Optional[int] = None,
    utilization_pct: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Calculate Community Cloud monthly cost shared across partner organisations.

    Shared fixed OPEX and shared compliance/admin staff are divided equally
    among member organisations, while dedicated capacity scales per workload.
    """
    comm = pricing["community_cloud"]
    member_orgs = max(
        1,
        int(
            member_orgs_override
            if member_orgs_override is not None
            else comm["default_member_organizations"]
        ),
    )

    avg_load = float(workload["avg_load_vcpu"])
    peak_load = max(float(workload["peak_load_vcpu"]), avg_load)
    storage_gb = float(workload["storage_gb"])
    amort_months = max(float(comm["amortisation_months"]), 1.0)
    effective_vcpu = (
        peak_load * (float(utilization_pct) / 100.0)
        if utilization_pct is not None
        else avg_load
    )

    # Shared fixed governance/facility/staff split across consortium members
    shared_fixed_share = float(comm["shared_fixed_opex_monthly"]) / member_orgs
    shared_staff_share = float(comm["shared_staff_monthly"]) / member_orgs

    # Dedicated capacity allocation inside the shared community pool
    dedicated_vcpu = math.ceil(peak_load)
    server_capex_monthly = (dedicated_vcpu * float(comm["server_capex_per_vcpu"])) / amort_months
    compute_opex = dedicated_vcpu * float(comm["opex_per_vcpu_month"])
    storage_monthly = storage_gb * (
        float(comm["storage_capex_per_gb"]) / amort_months
        + float(comm["storage_opex_per_gb_month"])
    )

    subtotal = (
        shared_fixed_share
        + shared_staff_share
        + server_capex_monthly
        + compute_opex
        + storage_monthly
    )
    governance_surcharge = subtotal * float(comm["governance_surcharge_pct"])
    total_monthly = subtotal + governance_surcharge

    lifetime_months = float(workload["expected_lifetime_months"])
    budget = float(workload["monthly_budget_usd"])

    return {
        "option_name": f"Community Cloud ({member_orgs} orgs)",
        "cloud_model": "Community Cloud",
        "pricing_tier": f"shared_consortium_{member_orgs}_members",
        "member_organizations": member_orgs,
        "effective_vcpu": round(effective_vcpu, 2),
        "compute_capex_monthly": round(server_capex_monthly, 2),
        "compute_opex_monthly": round(compute_opex, 2),
        "storage_monthly": round(storage_monthly, 2),
        "network_monthly": 0.0,
        "fixed_and_staff_monthly": round(shared_fixed_share + shared_staff_share, 2),
        "overhead_monthly": round(governance_surcharge, 2),
        "total_monthly_usd": round(total_monthly, 2),
        "lifetime_tco_usd": round(total_monthly * lifetime_months, 2),
        "within_budget": total_monthly <= budget,
        "budget_delta_usd": round(budget - total_monthly, 2),
    }


def calculate_all_costs(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    utilization_pct: Optional[float] = None,
    burst_share_override: Optional[float] = None,
    member_orgs_override: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Calculate costs for all six pricing options spanning the four cloud models.

    Returns:
        - options: list of cost breakdown dicts
        - options_df: pandas DataFrame sorted by monthly cost
        - model_best_monthly_cost: dict mapping each of the 4 cloud models
          to its lowest monthly cost (used directly by Module 2 scoring engine!)
        - cheapest_option: lowest-cost option dict
    """
    pub_od = calculate_public_cloud_cost(workload, pricing, "on_demand", utilization_pct)
    pub_1y = calculate_public_cloud_cost(workload, pricing, "reserved_1yr", utilization_pct)
    pub_3y = calculate_public_cloud_cost(workload, pricing, "reserved_3yr", utilization_pct)
    priv = calculate_private_cloud_cost(workload, pricing, utilization_pct)
    hyb = calculate_hybrid_cloud_cost(
        workload, pricing, utilization_pct, burst_share_override
    )
    comm = calculate_community_cloud_cost(
        workload, pricing, member_orgs_override, utilization_pct
    )

    options: List[Dict[str, Any]] = [pub_od, pub_1y, pub_3y, priv, hyb, comm]
    options_df = pd.DataFrame(options).sort_values("total_monthly_usd").reset_index(drop=True)

    # Best cost per deployment model for Module 2 scoring
    # (For Public Cloud, use 1-yr Reserved when lifetime >= 12 months, else On-Demand)
    lifetime = float(workload["expected_lifetime_months"])
    if lifetime >= 36:
        public_for_scoring = pub_3y["total_monthly_usd"]
    elif lifetime >= 12:
        public_for_scoring = pub_1y["total_monthly_usd"]
    else:
        public_for_scoring = pub_od["total_monthly_usd"]

    model_best_monthly_cost = {
        "Public Cloud": public_for_scoring,
        "Private Cloud": priv["total_monthly_usd"],
        "Hybrid Cloud": hyb["total_monthly_usd"],
        "Community Cloud": comm["total_monthly_usd"],
    }

    return {
        "options": options,
        "options_df": options_df,
        "model_best_monthly_cost": model_best_monthly_cost,
        "cheapest_option": options_df.iloc[0].to_dict(),
    }


def calculate_utilization_sweep(
    workload: Dict[str, Any],
    pricing: Dict[str, Any],
    member_orgs_override: Optional[int] = None,
    step: int = 5,
) -> Dict[str, Any]:
    """
    Sweep utilisation from 10% to 100% of peak capacity for sensitivity and break-even charts.

    Returns:
        - sweep_df: DataFrame with columns for utilisation % and each cloud option's monthly cost
        - breakeven_on_demand_pct: utilisation % where Private Cloud <= Public On-Demand (or None)
        - breakeven_reserved_3yr_pct: utilisation % where Private Cloud <= Public 3-Yr Reserved (or None)
    """
    rows: List[Dict[str, Any]] = []
    for util in range(10, 101, step):
        res = calculate_all_costs(
            workload,
            pricing,
            utilization_pct=float(util),
            member_orgs_override=member_orgs_override,
        )
        by_name = {opt["option_name"]: opt["total_monthly_usd"] for opt in res["options"]}
        comm_cost = next(
            opt["total_monthly_usd"]
            for opt in res["options"]
            if opt["cloud_model"] == "Community Cloud"
        )
        rows.append(
            {
                "utilization_pct": util,
                "Public On-Demand": by_name["Public Cloud (On-Demand)"],
                "Public 1-Yr Reserved": by_name["Public Cloud (1-Yr Reserved)"],
                "Public 3-Yr Reserved": by_name["Public Cloud (3-Yr Reserved)"],
                "Private Cloud": by_name["Private Cloud"],
                "Hybrid Cloud": by_name["Hybrid Cloud"],
                "Community Cloud": comm_cost,
            }
        )

    sweep_df = pd.DataFrame(rows)

    def _find_crossover(public_col: str) -> Optional[float]:
        """Linearly interpolate the utilization % where Private crosses below Public."""
        diffs = sweep_df["Private Cloud"] - sweep_df[public_col]
        for i in range(len(diffs) - 1):
            d1, d2 = diffs.iloc[i], diffs.iloc[i + 1]
            if d1 > 0 and d2 <= 0:
                u1 = sweep_df["utilization_pct"].iloc[i]
                u2 = sweep_df["utilization_pct"].iloc[i + 1]
                ratio = d1 / (d1 - d2)
                return round(u1 + ratio * (u2 - u1), 1)
        if diffs.iloc[0] <= 0:
            return float(sweep_df["utilization_pct"].iloc[0])
        return None

    return {
        "sweep_df": sweep_df,
        "breakeven_on_demand_pct": _find_crossover("Public On-Demand"),
        "breakeven_reserved_3yr_pct": _find_crossover("Public 3-Yr Reserved"),
    }


if __name__ == "__main__":
    # Standalone self-test for Module 3
    from src.data_loader import load_pricing_config, load_workloads_csv

    print("=== Module 3 Self-Test (Cost Calculator) ===")
    cfg = load_pricing_config()
    df = load_workloads_csv()

    for _, row in df.iterrows():
        wl = row.to_dict()
        costs = calculate_all_costs(wl, cfg)
        sweep = calculate_utilization_sweep(wl, cfg)
        print(f"\n{wl['workload_id']} - {wl['workload_name']} (Budget: ${wl['monthly_budget_usd']:,.0f}/mo)")
        print(
            costs["options_df"][
                ["option_name", "total_monthly_usd", "lifetime_tco_usd", "within_budget"]
            ].to_string(index=False)
        )
        print(
            f"  Break-even (Private vs Public On-Demand): {sweep['breakeven_on_demand_pct']}%"
        )

    print("\nModule 3 self-test passed successfully!")
