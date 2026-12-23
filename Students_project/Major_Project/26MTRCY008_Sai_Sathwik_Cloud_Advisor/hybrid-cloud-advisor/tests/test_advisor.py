"""
Module 7 - Comprehensive Automated Test Suite.

Tests every module in the Hybrid Cloud Cost and Placement Advisor:
    - Module 1: Data loading, pricing.json validation, CSV negative tests.
    - Module 2: Weight validation, mandatory compliance gates, top 3 factors, all 4 models winnable.
    - Module 3: Public/Private/Hybrid/Community cost formulas, zero hard-coding, break-even sweep.
    - Module 5: All 5 Plotly chart builders (with and without break-even points).
    - Module 6: Markdown and PDF generation across all 6 sample workloads.
    - Module 7: End-to-end Streamlit AppTest across all 6 UI sections.
"""

from __future__ import annotations

import copy
import unittest

from streamlit.testing.v1 import AppTest

from src.charts import (
    create_breakeven_chart,
    create_cost_breakdown_chart,
    create_cost_comparison_chart,
    create_score_comparison_chart,
    create_weighted_criteria_chart,
)
from src.cost_calculator import (
    calculate_all_costs,
    calculate_community_cloud_cost,
    calculate_hybrid_cloud_cost,
    calculate_private_cloud_cost,
    calculate_public_cloud_cost,
    calculate_utilization_sweep,
)
from src.data_loader import (
    PROJECT_ROOT,
    load_pricing_config,
    load_workloads_csv,
    validate_workloads_df,
)
from src.report_generator import generate_markdown_report, generate_pdf_report
from src.scoring_engine import (
    CLOUD_MODELS,
    check_eligibility,
    score_workload,
    validate_weights,
)


class TestModule1DataLoader(unittest.TestCase):
    def test_load_default_pricing(self):
        cfg = load_pricing_config()
        self.assertEqual(cfg["metadata"]["currency"], "USD")
        self.assertAlmostEqual(sum(cfg["default_scoring_weights"].values()), 100.0)

    def test_load_six_sample_workloads(self):
        df = load_workloads_csv()
        self.assertEqual(len(df), 6)
        self.assertNotIn("NaN", df["regulatory_constraints"].astype(str).tolist())

    def test_reject_peak_below_avg(self):
        df = load_workloads_csv().copy()
        df.loc[0, "peak_load_vcpu"] = 1
        df.loc[0, "avg_load_vcpu"] = 10
        ok, errs = validate_workloads_df(df)
        self.assertFalse(ok)
        self.assertTrue(any("peak_load_vcpu" in e for e in errs))

    def test_reject_invalid_data_classification(self):
        df = load_workloads_csv().copy()
        df.loc[0, "data_classification"] = "TopSecretInvalid"
        ok, errs = validate_workloads_df(df)
        self.assertFalse(ok)
        self.assertTrue(any("data_classification" in e for e in errs))

    def test_reject_missing_column(self):
        df = load_workloads_csv().drop(columns=["monthly_budget_usd"])
        ok, errs = validate_workloads_df(df)
        self.assertFalse(ok)
        self.assertTrue(any("Missing required columns" in e for e in errs))


class TestModule2ScoringEngine(unittest.TestCase):
    def setUp(self):
        self.cfg = load_pricing_config()
        self.df = load_workloads_csv()
        self.weights = self.cfg["default_scoring_weights"]

    def test_weights_must_total_100(self):
        bad_weights = dict(self.weights)
        bad_weights["security"] = 50
        with self.assertRaises(ValueError):
            validate_weights(bad_weights)

    def test_negative_weight_rejected(self):
        bad_weights = dict(self.weights)
        bad_weights["latency"] = -5
        bad_weights["security"] = 40
        with self.assertRaises(ValueError):
            validate_weights(bad_weights)

    def test_public_blocked_for_restricted_regulated_data(self):
        banking = self.df[self.df["workload_id"] == "WL-002"].iloc[0].to_dict()
        elig = check_eligibility(banking)
        self.assertFalse(elig["Public Cloud"]["eligible"])
        self.assertFalse(elig["Community Cloud"]["eligible"])
        self.assertTrue(elig["Private Cloud"]["eligible"])

    def test_hybrid_blocked_for_classified_defense(self):
        wl = self.df.iloc[0].to_dict()
        wl["data_classification"] = "Restricted"
        wl["regulatory_constraints"] = "DEFENSE;CLASSIFIED"
        elig = check_eligibility(wl)
        self.assertFalse(elig["Hybrid Cloud"]["eligible"])
        self.assertFalse(elig["Public Cloud"]["eligible"])
        self.assertTrue(elig["Private Cloud"]["eligible"])

    def test_all_four_cloud_models_can_be_recommended(self):
        seen = set()
        for _, row in self.df.iterrows():
            wl = row.to_dict()
            costs = calculate_all_costs(wl, self.cfg)
            res = score_workload(wl, self.weights, costs["model_best_monthly_cost"])
            self.assertEqual(len(res["top_three_factors"]), 3)
            self.assertIn(res["recommended_model"], CLOUD_MODELS)
            self.assertTrue(res["eligibility"][res["recommended_model"]]["eligible"])
            seen.add(res["recommended_model"])
        self.assertEqual(seen, set(CLOUD_MODELS))


class TestModule3CostCalculator(unittest.TestCase):
    def setUp(self):
        self.cfg = load_pricing_config()
        self.df = load_workloads_csv()

    def test_public_tier_ordering(self):
        wl = self.df.iloc[0].to_dict()
        od = calculate_public_cloud_cost(wl, self.cfg, "on_demand")["total_monthly_usd"]
        r1 = calculate_public_cloud_cost(wl, self.cfg, "reserved_1yr")["total_monthly_usd"]
        r3 = calculate_public_cloud_cost(wl, self.cfg, "reserved_3yr")["total_monthly_usd"]
        self.assertGreater(od, r1)
        self.assertGreater(r1, r3)

    def test_zero_hardcoding_pricing_json_changes_output(self):
        wl = self.df.iloc[0].to_dict()
        cfg_double = copy.deepcopy(self.cfg)
        cfg_double["public_cloud"]["on_demand_per_vcpu_hour"] *= 2.0
        base_cost = calculate_public_cloud_cost(wl, self.cfg, "on_demand")["compute_opex_monthly"]
        doubled_cost = calculate_public_cloud_cost(wl, cfg_double, "on_demand")["compute_opex_monthly"]
        self.assertAlmostEqual(doubled_cost, base_cost * 2.0, places=2)

    def test_community_cost_decreases_with_more_members(self):
        wl = self.df[self.df["workload_id"] == "WL-004"].iloc[0].to_dict()
        c3 = calculate_community_cloud_cost(wl, self.cfg, member_orgs_override=3)["total_monthly_usd"]
        c8 = calculate_community_cloud_cost(wl, self.cfg, member_orgs_override=8)["total_monthly_usd"]
        self.assertGreater(c3, c8)

    def test_hybrid_cost_increases_with_burst_share(self):
        wl = self.df[self.df["workload_id"] == "WL-003"].iloc[0].to_dict()
        low_b = calculate_hybrid_cloud_cost(wl, self.cfg, burst_share_override=0.10)["total_monthly_usd"]
        high_b = calculate_hybrid_cloud_cost(wl, self.cfg, burst_share_override=0.60)["total_monthly_usd"]
        self.assertGreater(high_b, low_b)

    def test_hybrid_sensitivity_uses_burst_share_override(self):
        wl = self.df[self.df["workload_id"] == "WL-003"].iloc[0].to_dict()
        low_b = calculate_hybrid_cloud_cost(
            wl, self.cfg, utilization_pct=95, burst_share_override=0.10
        )["total_monthly_usd"]
        high_b = calculate_hybrid_cloud_cost(
            wl, self.cfg, utilization_pct=95, burst_share_override=0.60
        )["total_monthly_usd"]
        self.assertGreater(high_b, low_b)

    def test_hybrid_fixed_cost_shares_are_configurable(self):
        wl = self.df[self.df["workload_id"] == "WL-003"].iloc[0].to_dict()
        changed_cfg = copy.deepcopy(self.cfg)
        changed_cfg["hybrid_cloud"]["private_fixed_opex_share"] = 0.0
        changed_cfg["hybrid_cloud"]["private_staff_allocation_share"] = 0.0

        base_fixed_cost = calculate_hybrid_cloud_cost(wl, self.cfg)["fixed_and_staff_monthly"]
        changed_fixed_cost = calculate_hybrid_cloud_cost(
            wl, changed_cfg
        )["fixed_and_staff_monthly"]
        self.assertGreater(base_fixed_cost, changed_fixed_cost)

    def test_private_fixed_across_utilization(self):
        wl = self.df[self.df["workload_id"] == "WL-002"].iloc[0].to_dict()
        p20 = calculate_private_cloud_cost(wl, self.cfg, utilization_pct=20)["total_monthly_usd"]
        p90 = calculate_private_cloud_cost(wl, self.cfg, utilization_pct=90)["total_monthly_usd"]
        self.assertEqual(p20, p90)

    def test_breakeven_exists_for_large_workload_and_none_for_tiny(self):
        tiny = self.df[self.df["workload_id"] == "WL-001"].iloc[0].to_dict()
        large = self.df[self.df["workload_id"] == "WL-002"].iloc[0].to_dict()
        self.assertIsNone(calculate_utilization_sweep(tiny, self.cfg)["breakeven_on_demand_pct"])
        be_large = calculate_utilization_sweep(large, self.cfg)["breakeven_on_demand_pct"]
        self.assertIsNotNone(be_large)
        self.assertGreater(be_large, 10.0)
        self.assertLess(be_large, 100.0)


class TestModule5And6ChartsReports(unittest.TestCase):
    def setUp(self):
        self.cfg = load_pricing_config()
        self.df = load_workloads_csv()

    def test_all_charts_build_for_all_workloads(self):
        for _, row in self.df.iterrows():
            wl = row.to_dict()
            costs = calculate_all_costs(wl, self.cfg)
            scores = score_workload(wl, self.cfg["default_scoring_weights"], costs["model_best_monthly_cost"])
            sweep = calculate_utilization_sweep(wl, self.cfg)
            for fig in [
                create_cost_comparison_chart(costs["options_df"], wl["monthly_budget_usd"]),
                create_cost_breakdown_chart(costs["options_df"]),
                create_breakeven_chart(
                    sweep["sweep_df"],
                    sweep["breakeven_on_demand_pct"],
                    sweep["breakeven_reserved_3yr_pct"],
                    50,
                ),
                create_score_comparison_chart(scores),
                create_weighted_criteria_chart(scores),
            ]:
                self.assertIn("data", fig.to_dict())

    def test_markdown_and_pdf_for_all_six_workloads(self):
        for _, row in self.df.iterrows():
            wl = row.to_dict()
            costs = calculate_all_costs(wl, self.cfg)
            scores = score_workload(wl, self.cfg["default_scoring_weights"], costs["model_best_monthly_cost"])
            sweep = calculate_utilization_sweep(wl, self.cfg)

            md = generate_markdown_report(wl, scores, costs, self.cfg, sweep["breakeven_on_demand_pct"])
            self.assertIn("Executive Recommendation", md)
            self.assertIn("Top Three Recommendation Factors", md)
            self.assertIn("Cost Comparison", md)

            pdf_bytes = generate_pdf_report(wl, scores, costs, self.cfg, sweep["breakeven_on_demand_pct"])
            self.assertTrue(pdf_bytes.startswith(b"%PDF"))
            self.assertGreater(len(pdf_bytes), 1500)


class TestModule4StreamlitUI(unittest.TestCase):
    def test_all_six_pages_render_without_exceptions(self):
        sections = [
            "Dashboard",
            "Workload Input",
            "Cloud Analysis",
            "Cost Comparison",
            "Sensitivity Analysis",
            "Reports",
        ]
        app_path = str(PROJECT_ROOT / "app.py")
        for sec in sections:
            at = AppTest.from_file(app_path, default_timeout=20).run()
            if sec != "Dashboard":
                at.sidebar.radio[0].set_value(sec).run()
            self.assertEqual(len(at.exception), 0, f"Error on section {sec}: {at.exception}")

    def test_sensitivity_slider_updates_cleanly(self):
        app_path = str(PROJECT_ROOT / "app.py")
        at = AppTest.from_file(app_path, default_timeout=20).run()
        at.sidebar.selectbox[0].set_value("WL-003").run()
        at.sidebar.radio[0].set_value("Sensitivity Analysis").run()
        self.assertEqual(len(at.exception), 0)
        at.slider[0].set_value(95).run()
        low_burst_cost = at.dataframe[0].value.loc[0, "Hybrid Cloud"]
        at.slider[1].set_value(90).run()
        self.assertEqual(len(at.exception), 0)
        high_burst_cost = at.dataframe[0].value.loc[0, "Hybrid Cloud"]
        self.assertNotEqual(high_burst_cost, low_burst_cost)


if __name__ == "__main__":
    unittest.main(verbosity=2)
