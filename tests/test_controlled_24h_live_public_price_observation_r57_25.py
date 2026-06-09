from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import controlled_24h_live_public_price_observation_r57_25 as mod


class R57_25ControlledLivePublicObservationTests(unittest.TestCase):
    def _patch_paths(self, root: Path):
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        out = mem / "r57_25_controlled_24h_live_public_price_observation"
        src = mem / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"
        return [
            patch.object(mod, "MEMORY_ROOT", mem),
            patch.object(mod, "SOURCE_R57_24_DIR", src),
            patch.object(mod, "OUTPUT_DIR", out),
            patch.object(mod, "SOURCE_R57_24_REPORT", src / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"),
            patch.object(mod, "SOURCE_R57_24_ENTRY_REPAIR", src / "r57_24_entry_reference_repair.csv"),
            patch.object(mod, "REPORT_JSON", out / "r57_25_controlled_24h_live_public_price_observation_report.json"),
            patch.object(mod, "PUBLIC_PRICE_OBSERVATION_CSV", out / "r57_25_public_price_observation_cycles.csv"),
            patch.object(mod, "POSITION_PNL_TIMESERIES_CSV", out / "r57_25_position_pnl_timeseries.csv"),
            patch.object(mod, "PORTFOLIO_PNL_TIMESERIES_CSV", out / "r57_25_portfolio_pnl_timeseries.csv"),
            patch.object(mod, "HWM_REVIEW_CSV", out / "r57_25_hwm_profit_locking_review.csv"),
            patch.object(mod, "CIRCUIT_BREAKER_REVIEW_CSV", out / "r57_25_circuit_breaker_review.csv"),
            patch.object(mod, "FINAL_OBSERVATION_JSON", out / "r57_25_final_observation_review.json"),
            patch.object(mod, "DASHBOARD_STATUS_JSON", out / "r57_25_dashboard_status.json"),
            patch.object(mod, "SAFETY_REVIEW_CSV", out / "r57_25_safety_boundary_review.csv"),
            patch.object(mod, "NEXT_RECOMMENDATION_JSON", out / "r57_25_next_step_recommendation.json"),
        ]

    def _seed(self, root: Path) -> None:
        src = root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"
        src.mkdir(parents=True)
        (src / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json").write_text(json.dumps({
            "r57_24_passed": True,
            "entry_reference_integrity_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
        }), encoding="utf-8")
        with (src / "r57_24_entry_reference_repair.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "paper_position_id", "symbol", "direction", "applied_budget_usd", "existing_reference_price",
                "first_public_price", "reference_price_equal_budget_blocked", "existing_reference_price_plausible",
                "repaired_entry_price", "repair_source",
            ])
            writer.writeheader()
            writer.writerow({"paper_position_id": "P1", "symbol": "BTCUSDT", "direction": "LONG", "applied_budget_usd": "250", "repaired_entry_price": "100", "repair_source": "TEST"})
            writer.writerow({"paper_position_id": "P2", "symbol": "BNBUSDT", "direction": "LONG", "applied_budget_usd": "125", "repaired_entry_price": "50", "repair_source": "TEST"})

    def test_uses_r57_24_repaired_references_and_writes_timeseries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            patches = self._patch_paths(root)
            for p in patches:
                p.start()
            self.addCleanup(lambda: [p.stop() for p in patches])
            prices = {("BTCUSDT", 1): 100.0, ("BTCUSDT", 2): 102.0, ("BNBUSDT", 1): 50.0, ("BNBUSDT", 2): 49.0}
            def fake_cycle(symbols, cycle_id, allow_public_network):
                return [{"cycle_id": cycle_id, "symbol": s, "public_price": prices[(s, cycle_id)], "provider": "binance", "public_route": mod.PUBLIC_TICKER_ROUTE, "fetch_status": "OK", "latency_ms": 1.0} for s in symbols]
            with patch.object(mod, "_fetch_cycle_prices", side_effect=fake_cycle):
                report = mod.run_review("LOCAL_OPERATOR", cycles=2, hours=24, allow_public_network=True, sleep_seconds=0.0, overwrite=True, progress=False)
            self.assertTrue(report["r57_25_passed"])
            self.assertEqual(report["successful_public_response_count"], 4)
            self.assertAlmostEqual(report["final_public_price_pnl_usd"], 2.5, places=6)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((root / "memory" / "auto_edge_discovery_engine_r56" / "r57_25_controlled_24h_live_public_price_observation" / "r57_25_portfolio_pnl_timeseries.csv").exists())

    def test_blocks_without_public_network_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            patches = self._patch_paths(root)
            for p in patches:
                p.start()
            self.addCleanup(lambda: [p.stop() for p in patches])
            report = mod.run_review("LOCAL_OPERATOR", cycles=1, hours=24, allow_public_network=False, sleep_seconds=0.0, overwrite=True, progress=False)
            self.assertFalse(report["r57_25_passed"])
            self.assertEqual(report["successful_public_response_count"], 0)
            self.assertIn("REPAIR_REQUIRED", report["next_step_allowed"])

    def test_budget_as_entry_is_rejected(self):
        self.assertTrue(mod._is_budget_misused_as_entry(125.0, 125.0))
        self.assertFalse(mod._is_budget_misused_as_entry(593.55, 125.0))


if __name__ == "__main__":
    unittest.main()
