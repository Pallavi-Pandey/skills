"""
Module 2 - Cloud Recommendation and Scoring Engine.

This module implements a transparent, beginner-friendly, rule-based scoring
system for comparing four cloud deployment models:
    1. Public Cloud
    2. Private Cloud
    3. Hybrid Cloud
    4. Community Cloud

It evaluates six criteria with configurable weights totaling 100%:
    - Security
    - Cost
    - Scalability
    - Control
    - Compliance
    - Latency

It also applies mandatory security/compliance eligibility checks and extracts
the three most influential factors behind the final recommendation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

CLOUD_MODELS: List[str] = [
    "Public Cloud",
    "Private Cloud",
    "Hybrid Cloud",
    "Community Cloud",
]

CRITERIA: List[str] = [
    "security",
    "cost",
    "scalability",
    "control",
    "compliance",
    "latency",
]

CRITERIA_LABELS: Dict[str, str] = {
    "security": "Security",
    "cost": "Cost Efficiency",
    "scalability": "Scalability & Elasticity",
    "control": "Control & Customization",
    "compliance": "Compliance & Governance",
    "latency": "Latency & Performance",
}

STRICT_REGULATIONS = {"PCI-DSS", "SOX", "HIPAA", "FEDRAMP", "ISO27001", "FISMA", "DEFENSE"}


def parse_regulations(raw_value: Any) -> List[str]:
    """Parse semicolon- or comma-separated regulatory constraints into uppercase tokens."""
    if raw_value is None:
        return []
    text = str(raw_value).strip()
    if not text or text.lower() == "none" or text.lower() == "nan":
        return []
    normalized = text.replace(",", ";")
    return [item.strip().upper() for item in normalized.split(";") if item.strip()]


def validate_weights(weights: Dict[str, float]) -> None:
    """Ensure all six scoring criteria are present and their weights sum to 100%."""
    missing = [c for c in CRITERIA if c not in weights]
    if missing:
        raise ValueError(f"Missing scoring weight(s): {', '.join(missing)}")
    if any(float(weights[c]) < 0 for c in CRITERIA):
        raise ValueError("Scoring weights cannot be negative.")
    total = sum(float(weights[c]) for c in CRITERIA)
    if abs(total - 100.0) > 0.01:
        raise ValueError(f"Scoring weights must total 100%, got {total:.2f}%.")


def check_eligibility(workload: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """
    Apply mandatory compliance and security eligibility rules.

    Returns a dictionary keyed by cloud model with:
        - eligible (bool)
        - status (str): "Eligible" or "Ineligible"
        - reason (str)
    """
    data_class = str(workload.get("data_classification", "Internal")).strip()
    residency = str(workload.get("data_residency_required", "No")).strip().lower() == "yes"
    shared_need = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"
    regs = set(parse_regulations(workload.get("regulatory_constraints", "None")))
    has_strict_reg = len(regs.intersection(STRICT_REGULATIONS)) > 0

    results: Dict[str, Dict[str, Any]] = {}

    # Public Cloud gate: Restricted regulated data with residency/strict mandate
    if data_class == "Restricted" and (residency or has_strict_reg):
        reg_text = ", ".join(sorted(regs)) if regs else "data residency"
        results["Public Cloud"] = {
            "eligible": False,
            "status": "Ineligible",
            "reason": (
                f"Blocked by mandatory policy: Restricted data under {reg_text} "
                "cannot reside exclusively on a multi-tenant Public Cloud."
            ),
        }
    else:
        results["Public Cloud"] = {
            "eligible": True,
            "status": "Eligible",
            "reason": "Meets security and compliance baseline requirements.",
        }

    # Private Cloud is always eligible from a security/compliance perspective
    results["Private Cloud"] = {
        "eligible": True,
        "status": "Eligible",
        "reason": "Single-tenant dedicated environment supports strict controls and residency.",
    }

    # Hybrid Cloud gate: Only block if defense/classified mandate prohibits any public burst
    if data_class == "Restricted" and ("DEFENSE" in regs or "CLASSIFIED" in regs):
        results["Hybrid Cloud"] = {
            "eligible": False,
            "status": "Ineligible",
            "reason": (
                "Blocked by mandatory policy: Defense/classified workloads prohibit "
                "any connection or bursting to Public Cloud."
            ),
        }
    else:
        if data_class == "Restricted" and has_strict_reg:
            reason = (
                "Eligible only if Restricted data remains strictly on the private tier "
                "and non-sensitive compute bursts to Public Cloud."
            )
        else:
            reason = "Meets baseline requirements with private data tier and public burst."
        results["Hybrid Cloud"] = {
            "eligible": True,
            "status": "Eligible",
            "reason": reason,
        }

    # Community Cloud gate: Solo Restricted workloads without a consortium cannot use shared infra
    if data_class == "Restricted" and not shared_need:
        results["Community Cloud"] = {
            "eligible": False,
            "status": "Ineligible",
            "reason": (
                "Blocked by policy: Restricted data requires dedicated tenancy unless "
                "governed by an approved shared industry consortium."
            ),
        }
    else:
        reason = (
            "Well-aligned with shared consortium governance and sector compliance."
            if shared_need
            else "Eligible in principle, though typically reserved for multi-organisation consortia."
        )
        results["Community Cloud"] = {
            "eligible": True,
            "status": "Eligible",
            "reason": reason,
        }

    return results


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Keep every raw score safely within 0..100."""
    return max(low, min(high, round(value, 2)))


def _score_security(workload: Dict[str, Any]) -> Dict[str, float]:
    """Score how well each model matches data sensitivity and isolation needs."""
    data_class = str(workload.get("data_classification", "Internal")).strip()
    shared_need = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"

    table = {
        "Public": {
            "Public Cloud": 82,
            "Private Cloud": 88,
            "Hybrid Cloud": 80,
            "Community Cloud": 70,
        },
        "Internal": {
            "Public Cloud": 78,
            "Private Cloud": 88,
            "Hybrid Cloud": 84,
            "Community Cloud": 75,
        },
        "Confidential": {
            "Public Cloud": 52,
            "Private Cloud": 94,
            "Hybrid Cloud": 88,
            "Community Cloud": 84 if shared_need else 74,
        },
        "Restricted": {
            "Public Cloud": 22,
            "Private Cloud": 97,
            "Hybrid Cloud": 84,
            "Community Cloud": 95 if shared_need else 65,
        },
    }
    return table.get(data_class, table["Internal"]).copy()


def _score_compliance(workload: Dict[str, Any]) -> Dict[str, float]:
    """Score compliance and data residency suitability."""
    regs = set(parse_regulations(workload.get("regulatory_constraints", "None")))
    residency = str(workload.get("data_residency_required", "No")).strip().lower() == "yes"
    shared_need = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"
    num_strict = len(regs.intersection(STRICT_REGULATIONS))

    if not regs and not residency:
        return {
            "Public Cloud": 90,
            "Private Cloud": 85,
            "Hybrid Cloud": 85,
            "Community Cloud": 75,
        }

    # Stronger regulatory burden boosts Private and consortium-backed Community
    if num_strict >= 2:
        scores = {
            "Public Cloud": 32,
            "Private Cloud": 96,
            "Hybrid Cloud": 80,
            "Community Cloud": 90 if shared_need else 68,
        }
    elif num_strict == 1:
        scores = {
            "Public Cloud": 45,
            "Private Cloud": 93,
            "Hybrid Cloud": 84,
            "Community Cloud": 95 if shared_need else 72,
        }
    else:
        scores = {
            "Public Cloud": 68,
            "Private Cloud": 90,
            "Hybrid Cloud": 85,
            "Community Cloud": 82 if shared_need else 72,
        }

    if residency:
        scores["Public Cloud"] = _clamp(scores["Public Cloud"] - 12)
        scores["Private Cloud"] = _clamp(scores["Private Cloud"] + 3)
        scores["Hybrid Cloud"] = _clamp(scores["Hybrid Cloud"] + 2)
        if shared_need:
            scores["Community Cloud"] = _clamp(scores["Community Cloud"] + 3)

    return scores


def _score_scalability(workload: Dict[str, Any]) -> Dict[str, float]:
    """Score elasticity based on peak-to-average load ratio and traffic pattern."""
    avg_load = max(float(workload.get("avg_load_vcpu", 1)), 0.1)
    peak_load = max(float(workload.get("peak_load_vcpu", avg_load)), avg_load)
    burst_ratio = peak_load / avg_load
    pattern = str(workload.get("traffic_pattern", "Variable")).strip()

    if burst_ratio >= 3.0 or pattern in {"Spiky", "Seasonal"}:
        # Very spiky or seasonal workloads benefit most from elastic Public or Hybrid bursting
        if avg_load >= 10:
            # Large steady base + huge peak => Hybrid Cloud shines
            return {
                "Public Cloud": 94,
                "Private Cloud": 35,
                "Hybrid Cloud": 97,
                "Community Cloud": 48,
            }
        return {
            "Public Cloud": 98,
            "Private Cloud": 32,
            "Hybrid Cloud": 84,
            "Community Cloud": 42,
        }
    if burst_ratio >= 1.8 or pattern in {"Bursty", "Variable"}:
        return {
            "Public Cloud": 92,
            "Private Cloud": 52,
            "Hybrid Cloud": 90,
            "Community Cloud": 58,
        }
    # Steady workload: predictable capacity fits Private/Community well
    return {
        "Public Cloud": 78,
        "Private Cloud": 88,
        "Hybrid Cloud": 76,
        "Community Cloud": 84,
    }


def _score_control(workload: Dict[str, Any]) -> Dict[str, float]:
    """Score hardware/software control, lifetime commitment, and governance model."""
    lifetime = float(workload.get("expected_lifetime_months", 24))
    data_class = str(workload.get("data_classification", "Internal")).strip()
    shared_need = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"

    # Short-lived projects don't want heavy hardware ownership overhead
    if lifetime <= 18:
        scores = {
            "Public Cloud": 88,
            "Private Cloud": 45,
            "Hybrid Cloud": 68,
            "Community Cloud": 52,
        }
    elif lifetime >= 48:
        scores = {
            "Public Cloud": 52,
            "Private Cloud": 96,
            "Hybrid Cloud": 82,
            "Community Cloud": 90 if shared_need else 66,
        }
    else:
        scores = {
            "Public Cloud": 65,
            "Private Cloud": 86,
            "Hybrid Cloud": 84,
            "Community Cloud": 84 if shared_need else 62,
        }

    if data_class == "Restricted":
        scores["Private Cloud"] = _clamp(scores["Private Cloud"] + 3)
        scores["Public Cloud"] = _clamp(scores["Public Cloud"] - 10)
    if shared_need:
        scores["Community Cloud"] = _clamp(scores["Community Cloud"] + 10)
        # Slight penalty for solo Private on multi-org shared governance needs
        scores["Private Cloud"] = _clamp(scores["Private Cloud"] - 4)

    return scores


def _score_latency(workload: Dict[str, Any]) -> Dict[str, float]:
    """Score latency suitability from max_latency_ms."""
    latency_ms = float(workload.get("max_latency_ms", 100))

    if latency_ms <= 20:
        # Ultra-low latency favors local/dedicated Private infrastructure
        return {
            "Public Cloud": 55,
            "Private Cloud": 96,
            "Hybrid Cloud": 82,
            "Community Cloud": 78,
        }
    if latency_ms <= 60:
        return {
            "Public Cloud": 75,
            "Private Cloud": 90,
            "Hybrid Cloud": 86,
            "Community Cloud": 84,
        }
    # Relaxed latency works well anywhere; Public CDNs/regions shine
    return {
        "Public Cloud": 92,
        "Private Cloud": 80,
        "Hybrid Cloud": 82,
        "Community Cloud": 76,
    }


def _score_cost(
    workload: Dict[str, Any],
    cost_summary: Optional[Dict[str, float]] = None,
) -> Dict[str, float]:
    """
    Score cost efficiency (0-100).

    If Module 3 calculated costs are supplied (cost_summary mapping cloud model
    -> lowest monthly USD cost), score proportionally against the cheapest option
    and the user's monthly budget. Otherwise fall back to a simple heuristic so
    Module 2 can run standalone.
    """
    budget = max(float(workload.get("monthly_budget_usd", 1000)), 1.0)

    if cost_summary:
        # Use best monthly cost per model (e.g. min of On-Demand/Reserved for Public)
        valid_costs = {m: float(cost_summary[m]) for m in CLOUD_MODELS if m in cost_summary}
        min_cost = max(min(valid_costs.values()), 1.0)

        scores: Dict[str, float] = {}
        for model in CLOUD_MODELS:
            cost = valid_costs.get(model, min_cost * 2)
            # Ratio relative to the cheapest model: 1.0 -> 95, 2.0 -> 47.5
            relative_score = 95.0 * (min_cost / max(cost, 1.0))
            # Bonus if within budget; gentle penalty if over budget
            if cost <= budget:
                budget_adj = 5.0
            else:
                over_pct = (cost - budget) / budget
                budget_adj = -min(25.0, over_pct * 30.0)
            scores[model] = _clamp(relative_score + budget_adj)
        return scores

    # Standalone heuristic fallback (used only when Module 3 costs are not passed)
    avg_load = float(workload.get("avg_load_vcpu", 4))
    peak_load = max(float(workload.get("peak_load_vcpu", avg_load)), avg_load)
    burst_ratio = peak_load / max(avg_load, 0.1)
    lifetime = float(workload.get("expected_lifetime_months", 24))
    shared_need = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"

    if shared_need:
        return {"Public Cloud": 70, "Private Cloud": 62, "Hybrid Cloud": 68, "Community Cloud": 94}
    if burst_ratio >= 3.0 and avg_load >= 10:
        return {"Public Cloud": 76, "Private Cloud": 45, "Hybrid Cloud": 92, "Community Cloud": 60}
    if avg_load <= 12 or lifetime <= 18:
        return {"Public Cloud": 95, "Private Cloud": 38, "Hybrid Cloud": 72, "Community Cloud": 55}
    return {"Public Cloud": 72, "Private Cloud": 88, "Hybrid Cloud": 80, "Community Cloud": 74}


def _explain_factor(
    criterion: str,
    workload: Dict[str, Any],
    recommended_model: str,
    raw_score: float,
    weighted_points: float,
    cost_summary: Optional[Dict[str, float]] = None,
) -> str:
    """Generate a clear, beginner-friendly sentence for a top recommendation factor."""
    label = CRITERIA_LABELS[criterion]
    avg_load = workload.get("avg_load_vcpu", 0)
    peak_load = workload.get("peak_load_vcpu", 0)
    data_class = workload.get("data_classification", "Internal")
    regs = workload.get("regulatory_constraints", "None")
    pattern = workload.get("traffic_pattern", "Variable")
    latency = workload.get("max_latency_ms", 100)
    lifetime = workload.get("expected_lifetime_months", 24)
    shared = str(workload.get("shared_community_need", "No")).strip().lower() == "yes"

    if criterion == "security":
        return (
            f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
            f"{recommended_model} aligns best with '{data_class}' data classification"
            f"{' and shared consortium trust boundaries' if shared and recommended_model == 'Community Cloud' else ''}."
        )
    if criterion == "compliance":
        reg_desc = regs if regs and str(regs).lower() != "none" else "minimal"
        return (
            f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
            f"Supports regulatory requirements ({reg_desc}) and residency needs."
        )
    if criterion == "scalability":
        return (
            f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
            f"Handles {pattern.lower()} demand swinging from {avg_load} to {peak_load} vCPUs."
        )
    if criterion == "cost":
        if cost_summary and recommended_model in cost_summary:
            est = cost_summary[recommended_model]
            return (
                f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
                f"Estimated at ${est:,.0f}/month against a ${float(workload.get('monthly_budget_usd', 0)):,.0f} budget."
            )
        return (
            f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
            f"Cost structure fits a {lifetime}-month workload within the target budget."
        )
    if criterion == "control":
        return (
            f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
            f"Offers the right ownership level for a {lifetime}-month deployment horizon."
        )
    return (
        f"{label} ({weighted_points:.1f} pts, score {raw_score:.0f}/100): "
        f"Well suited to the {latency} ms latency target."
    )


def score_workload(
    workload: Dict[str, Any],
    weights: Dict[str, float],
    cost_summary: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """
    Score all four cloud models for a single workload.

    Args:
        workload: Dictionary containing workload attributes.
        weights: Dictionary mapping the 6 criteria to weights summing to 100.
        cost_summary: Optional mapping of cloud model -> monthly USD cost from Module 3.

    Returns:
        Dictionary with eligibility, raw_scores, weighted_contributions, total_scores,
        recommended_model, ranking, top_three_factors, and justification.
    """
    validate_weights(weights)
    eligibility = check_eligibility(workload)

    raw_by_criterion: Dict[str, Dict[str, float]] = {
        "security": _score_security(workload),
        "cost": _score_cost(workload, cost_summary),
        "scalability": _score_scalability(workload),
        "control": _score_control(workload),
        "compliance": _score_compliance(workload),
        "latency": _score_latency(workload),
    }

    # Combine raw criterion scores using configured weights
    weighted_contributions: Dict[str, Dict[str, float]] = {m: {} for m in CLOUD_MODELS}
    total_scores: Dict[str, float] = {}

    for model in CLOUD_MODELS:
        total = 0.0
        for criterion in CRITERIA:
            weight_pct = float(weights[criterion])
            raw_val = float(raw_by_criterion[criterion][model])
            points = round(raw_val * (weight_pct / 100.0), 2)
            weighted_contributions[model][criterion] = points
            total += points
        total_scores[model] = round(total, 2)

    # Choose highest-scoring ELIGIBLE cloud model
    eligible_models = [m for m in CLOUD_MODELS if eligibility[m]["eligible"]]
    if not eligible_models:
        eligible_models = ["Private Cloud"]  # Defensive fallback

    ranking = sorted(
        CLOUD_MODELS,
        key=lambda m: (eligibility[m]["eligible"], total_scores[m]),
        reverse=True,
    )
    recommended_model = ranking[0]
    runner_up = ranking[1]

    # Identify top 3 weighted factors behind the recommended model
    sorted_criteria = sorted(
        CRITERIA,
        key=lambda c: weighted_contributions[recommended_model][c],
        reverse=True,
    )
    top_three_factors = [
        {
            "criterion": c,
            "label": CRITERIA_LABELS[c],
            "weight_pct": float(weights[c]),
            "raw_score": raw_by_criterion[c][recommended_model],
            "weighted_points": weighted_contributions[recommended_model][c],
            "explanation": _explain_factor(
                c,
                workload,
                recommended_model,
                raw_by_criterion[c][recommended_model],
                weighted_contributions[recommended_model][c],
                cost_summary,
            ),
        }
        for c in sorted_criteria[:3]
    ]

    # Plain-English justification paragraph
    top_names = ", ".join(f["label"] for f in top_three_factors)
    blocked = [m for m in CLOUD_MODELS if not eligibility[m]["eligible"]]
    blocked_text = (
        f" Excluded by compliance/security policy: {', '.join(blocked)}."
        if blocked
        else " All four cloud models passed mandatory eligibility checks."
    )
    justification = (
        f"**{recommended_model}** is recommended for **{workload.get('workload_name', 'this workload')}** "
        f"with a weighted score of **{total_scores[recommended_model]:.1f}/100**, ahead of "
        f"{runner_up} ({total_scores[runner_up]:.1f}/100). "
        f"The decision was primarily driven by **{top_names}**.{blocked_text}"
    )

    return {
        "workload_id": workload.get("workload_id", "CUSTOM"),
        "workload_name": workload.get("workload_name", "Custom Workload"),
        "weights_used": dict(weights),
        "eligibility": eligibility,
        "raw_scores": raw_by_criterion,
        "weighted_contributions": weighted_contributions,
        "total_scores": total_scores,
        "ranking": ranking,
        "recommended_model": recommended_model,
        "runner_up": runner_up,
        "top_three_factors": top_three_factors,
        "justification": justification,
    }


if __name__ == "__main__":
    # Standalone self-test for Module 2
    from src.data_loader import load_pricing_config, load_workloads_csv

    print("=== Module 2 Self-Test (Standalone Scoring Engine) ===")
    cfg = load_pricing_config()
    weights = cfg["default_scoring_weights"]
    df = load_workloads_csv()

    seen_models = set()
    for _, row in df.iterrows():
        res = score_workload(row.to_dict(), weights)
        seen_models.add(res["recommended_model"])
        top_labels = [f["label"] for f in res["top_three_factors"]]
        print(
            f"{res['workload_id']} | {res['workload_name']:<32} -> "
            f"{res['recommended_model']:<15} ({res['total_scores'][res['recommended_model']]:5.1f}/100) "
            f"| Top 3: {', '.join(top_labels)}"
        )

    print(f"\nUnique recommended models across 6 workloads: {sorted(seen_models)}")
    assert len(seen_models) == 4, f"Expected all 4 cloud models, got {seen_models}"
    print("Module 2 self-test passed successfully!")
