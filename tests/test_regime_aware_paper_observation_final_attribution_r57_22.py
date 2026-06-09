from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import regime_aware_paper_observation_final_attribution_r57_22 as mod
from tools.audit_r57_22_24h_regime_aware_paper_observation_final_attribution import run_audit


class R57_22FinalAttributionTests(unittest.TestCase):
    def _seed_source(self, root: Path) -> None:
        source_dir = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review"
        source_dir.mkdir(parents=True, exist_ok=True)
        report = {
            "r57_21_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "selected_short_budget_usd": 0.0,
            "selected_long_budget_usd": 500.0,
            "review_hours": 24,
            "runtime_lifecycle_cycle_count": 24,
            "open_paper_position_count": 3,
            "closed_paper_position_count": 0,
            "total_allocated_budget_usd": 500.0,
            "total_unrealized_pnl_usd": 33.001005,
            "positive_position_count": 3,
            "negative_position_count": 0,
            "flat_position_count": 0,
            "session_hwm_usd": 33.001005,
            "drawdown_from_hwm_usd": 0.0,
            "hwm_risk_budget_multiplier": 1.0,
            "circuit_breaker_triggered": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "live_trading": False,
            "network_used": False,
        }
        (source_dir / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json").write_text(json.dumps(report), encoding="utf-8")
        (source_dir / "r57_21_final_review.json").write_text(json.dumps({"final_review_created": True, "total_unrealized_pnl_usd": 33.001005}), encoding="utf-8")
        (source_dir / "r57_21_interim_review.json").write_text(json.dumps({"interim_review_status": "ok"}), encoding="utf-8")
        with (source_dir / "r57_21_open_position_state.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["paper_position_id", "operator_id", "symbol", "direction", "regime_v2", "confidence_tier", "applied_budget_usd", "position_state", "paper_unrealized_pnl_usd", "paper_order_request_created", "real_order_request_created"])
            writer.writerow(["R57_19_PAPER_01_BTCUSDT", "LOCAL_OPERATOR", "BTCUSDT", "LONG", "EXTREME_BULL", "LOW", "250.0", "OPEN_PAPER_OBSERVATION", "13.15717", "False", "False"])
            writer.writerow(["R57_19_PAPER_02_BNBUSDT", "LOCAL_OPERATOR", "BNBUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "OPEN_PAPER_OBSERVATION", "6.715795", "False", "False"])
            writer.writerow(["R57_19_PAPER_03_SOLUSDT", "LOCAL_OPERATOR", "SOLUSDT", "LONG", "EXTREME_BULL", "LOW", "125.0", "OPEN_PAPER_OBSERVATION", "13.12804", "False", "False"])
        with (source_dir / "r57_21_pnl_timeseries.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["cycle_id", "review_hours", "open_position_count", "total_allocated_budget_usd", "total_unrealized_pnl_usd", "session_hwm_usd", "drawdown_from_hwm_usd", "hwm_risk_budget_multiplier", "profit_locking_hwm_active", "circuit_breaker_triggered", "paper_order_request_created", "real_order_request_created"])
            for cycle in range(1, 25):
                writer.writerow([cycle, 24, 3, 500.0, 33.001005, 33.001005, 0.0, 1.0, False, False, False, False])
        with (source_dir / "r57_21_safety_boundary_review.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["check", "passed", "detail"])
            writer.writerow(["NO_ORDER_REQUESTS_CREATED", "True", "no orders"])
            writer.writerow(["NO_REAL_ORDERS_OR_LIVE_TRADING", "True", "safe"])

    def test_audit_passes(self) -> None:
        report = run_audit()
        self.assertEqual(report["overall_status"], "PASS")
        self.assertEqual(report["fail_count"], 0)

    def test_final_attribution_outputs_review_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_source(root)
            src = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review"
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            with patch.object(mod, "SOURCE_R57_21_REPORT", src / "r57_21_controlled_regime_aware_24h_paper_observation_lifecycle_review_report.json"), \
                 patch.object(mod, "SOURCE_R57_21_FINAL_REVIEW", src / "r57_21_final_review.json"), \
                 patch.object(mod, "SOURCE_R57_21_INTERIM_REVIEW", src / "r57_21_interim_review.json"), \
                 patch.object(mod, "SOURCE_R57_21_PNL_TIMESERIES", src / "r57_21_pnl_timeseries.csv"), \
                 patch.object(mod, "SOURCE_R57_21_OPEN_POSITIONS", src / "r57_21_open_position_state.csv"), \
                 patch.object(mod, "SOURCE_R57_21_SAFETY", src / "r57_21_safety_boundary_review.csv"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"), \
                 patch.object(mod, "POSITION_ATTRIBUTION_CSV", out / "r57_22_position_attribution.csv"), \
                 patch.object(mod, "REGIME_ATTRIBUTION_CSV", out / "r57_22_regime_attribution.csv"), \
                 patch.object(mod, "RISK_ATTRIBUTION_CSV", out / "r57_22_risk_attribution.csv"), \
                 patch.object(mod, "PERFORMANCE_SUMMARY_JSON", out / "r57_22_performance_summary.json"), \
                 patch.object(mod, "NEXT_STEP_RECOMMENDATION_JSON", out / "r57_22_next_step_recommendation.json"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_22_safety_boundary_review.csv"):
                report = mod.run(output_dir=out, overwrite=True, operator_id="LOCAL_OPERATOR")
            self.assertTrue(report["r57_22_passed"])
            self.assertEqual(report["open_paper_position_count"], 3)
            self.assertEqual(report["closed_paper_position_count"], 0)
            self.assertAlmostEqual(report["total_unrealized_pnl_usd"], 33.001005)
            self.assertTrue(report["pnl_series_flat"])
            self.assertFalse(report["budget_expansion_allowed_now"])
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((out / "r57_22_position_attribution.csv").exists())
            self.assertTrue((out / "r57_22_next_step_recommendation.json").exists())

    def test_missing_source_is_held(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / "memory" / "auto_edge_discovery_engine_r56" / mod.OUTPUT_DIR_NAME
            with patch.object(mod, "SOURCE_R57_21_REPORT", root / "missing.json"), \
                 patch.object(mod, "SOURCE_R57_21_SAFETY", root / "missing.csv"), \
                 patch.object(mod, "REPORT_FILE", out / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"), \
                 patch.object(mod, "POSITION_ATTRIBUTION_CSV", out / "r57_22_position_attribution.csv"), \
                 patch.object(mod, "REGIME_ATTRIBUTION_CSV", out / "r57_22_regime_attribution.csv"), \
                 patch.object(mod, "RISK_ATTRIBUTION_CSV", out / "r57_22_risk_attribution.csv"), \
                 patch.object(mod, "PERFORMANCE_SUMMARY_JSON", out / "r57_22_performance_summary.json"), \
                 patch.object(mod, "NEXT_STEP_RECOMMENDATION_JSON", out / "r57_22_next_step_recommendation.json"), \
                 patch.object(mod, "SAFETY_BOUNDARY_REVIEW_CSV", out / "r57_22_safety_boundary_review.csv"):
                report = mod.run(output_dir=out, overwrite=True)
            self.assertFalse(report["r57_22_passed"])
            self.assertIn("SOURCE_R57_21_REPORT_MISSING", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
