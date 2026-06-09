from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import final_live_public_paper_observation_graduation_gate_r57_26 as mod


class R57_26FinalGraduationGateTests(unittest.TestCase):
    def _patch_paths(self, root: Path):
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        src = mem / "r57_25_controlled_24h_live_public_price_observation"
        out = mem / "r57_26_final_live_public_paper_observation_graduation_gate"
        return [
            patch.object(mod, "MEMORY_ROOT", mem),
            patch.object(mod, "SOURCE_R57_25_DIR", src),
            patch.object(mod, "OUTPUT_DIR", out),
            patch.object(mod, "SOURCE_R57_25_REPORT", src / "r57_25_controlled_24h_live_public_price_observation_report.json"),
            patch.object(mod, "SOURCE_R57_25_PORTFOLIO_TS", src / "r57_25_portfolio_pnl_timeseries.csv"),
            patch.object(mod, "SOURCE_R57_25_POSITION_TS", src / "r57_25_position_pnl_timeseries.csv"),
            patch.object(mod, "SOURCE_R57_25_SAFETY", src / "r57_25_safety_boundary_review.csv"),
            patch.object(mod, "REPORT_JSON", out / "r57_26_final_live_public_paper_observation_graduation_gate_report.json"),
            patch.object(mod, "PERFORMANCE_ATTRIBUTION_CSV", out / "r57_26_performance_attribution.csv"),
            patch.object(mod, "STABILITY_ATTRIBUTION_CSV", out / "r57_26_stability_attribution.csv"),
            patch.object(mod, "BUDGET_DECISION_JSON", out / "r57_26_budget_decision.json"),
            patch.object(mod, "FINAL_RUNTIME_PLAN_JSON", out / "r57_26_final_runtime_plan.json"),
            patch.object(mod, "SAFETY_REVIEW_CSV", out / "r57_26_safety_boundary_review.csv"),
            patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_26_dashboard_status.json"),
        ]

    def _seed(self, root: Path, final_pnl: float = 0.407058, final_return: float = 0.081412, fetch_failures: int = 0):
        src = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_25_controlled_24h_live_public_price_observation"
        src.mkdir(parents=True)
        (src / "r57_25_controlled_24h_live_public_price_observation_report.json").write_text(json.dumps({
            "r57_25_passed": fetch_failures == 0,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
            "observation_hours": 24.0,
            "live_public_observation_cycle_count": 24,
            "successful_public_response_count": 72 if fetch_failures == 0 else 0,
            "fetch_failure_count": fetch_failures,
            "total_allocated_budget_usd": 500.0,
            "final_public_price_pnl_usd": final_pnl,
            "final_return_on_allocated_percent": final_return,
            "final_positive_position_count": 3,
            "final_negative_position_count": 0,
            "final_flat_position_count": 0,
            "circuit_breaker_triggered": False,
            "activation_allowed": False,
            "runtime_change_allowed": False,
            "order_creation_allowed": False,
            "paper_order_request_created": False,
            "real_order_request_created": False,
            "real_order_submitted": False,
            "private_endpoint_used": False,
            "signed_request_used": False,
            "order_endpoint_used": False,
            "live_trading": False,
        }), encoding="utf-8")
        with (src / "r57_25_portfolio_pnl_timeseries.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["cycle_id", "total_public_price_pnl_usd"])
            writer.writeheader()
            for i in range(1, 25):
                writer.writerow({"cycle_id": i, "total_public_price_pnl_usd": round(final_pnl * i / 24.0, 6)})
        with (src / "r57_25_position_pnl_timeseries.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["cycle_id", "paper_position_id", "symbol", "direction", "entry_price", "public_price", "price_delta_percent", "applied_budget_usd", "paper_pnl_usd", "pnl_status", "paper_order_request_created", "real_order_request_created"])
            writer.writeheader()
            writer.writerow({"cycle_id": 24, "paper_position_id": "P1", "symbol": "BTCUSDT", "direction": "LONG", "entry_price": 100, "public_price": 101, "price_delta_percent": 1, "applied_budget_usd": 250, "paper_pnl_usd": final_pnl, "pnl_status": "VALID_PUBLIC_PRICE_OBSERVATION", "paper_order_request_created": False, "real_order_request_created": False})
        with (src / "r57_25_safety_boundary_review.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["check", "passed", "detail"])
            writer.writeheader()
            writer.writerow({"check": "NO_ORDER_REQUESTS_CREATED", "passed": "True", "detail": "ok"})
            writer.writerow({"check": "BUDGET_EXPANSION_BLOCKED", "passed": "True", "detail": "ok"})

    def test_final_gate_extends_without_budget_expansion_for_small_positive_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            patches = self._patch_paths(root)
            for p in patches:
                p.start()
            self.addCleanup(lambda: [p.stop() for p in patches])
            report = mod.run_review("LOCAL_OPERATOR", overwrite=True, progress=False)
            self.assertTrue(report["r57_26_passed"])
            self.assertIn("EXTEND_72H", report["r57_26_decision"])
            self.assertFalse(report["budget_expansion_allowed_now"])
            self.assertFalse(report["real_order_request_created"])
            self.assertTrue((root / "memory" / "auto_edge_discovery_engine_r56" / "r57_26_final_live_public_paper_observation_graduation_gate" / "r57_26_budget_decision.json").exists())

    def test_repair_required_when_source_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, fetch_failures=2)
            patches = self._patch_paths(root)
            for p in patches:
                p.start()
            self.addCleanup(lambda: [p.stop() for p in patches])
            report = mod.run_review("LOCAL_OPERATOR", overwrite=True, progress=False)
            self.assertFalse(report["r57_26_passed"])
            self.assertIn("REPAIR", report["r57_26_decision"])
            self.assertIn("SOURCE_R57_25_NOT_PASSED", report["blocker_summary"])

    def test_series_stats(self):
        rows = [{"total_public_price_pnl_usd": "1"}, {"total_public_price_pnl_usd": "-1"}, {"total_public_price_pnl_usd": "0"}]
        stats = mod._series_stats(rows)
        self.assertEqual(stats["cycle_count"], 3)
        self.assertEqual(stats["positive_cycle_count"], 1)
        self.assertEqual(stats["negative_cycle_count"], 1)
        self.assertEqual(stats["flat_cycle_count"], 1)


if __name__ == "__main__":
    unittest.main()
