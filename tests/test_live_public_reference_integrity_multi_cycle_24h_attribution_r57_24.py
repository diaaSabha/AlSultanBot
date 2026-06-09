from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import live_public_reference_integrity_multi_cycle_24h_attribution_r57_24 as mod


class R57_24ReferenceIntegrityTests(unittest.TestCase):
    def _seed(self, root: Path) -> None:
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        src22 = mem / "r57_22_24h_regime_aware_paper_observation_final_attribution"
        src19 = mem / "r57_19_controlled_regime_aware_paper_observation_manual_start"
        src22.mkdir(parents=True)
        src19.mkdir(parents=True)
        (src22 / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json").write_text(json.dumps({
            "r57_22_passed": True,
            "selected_regime_v2": "EXTREME_BULL",
            "selected_confidence_tier": "LOW",
        }), encoding="utf-8")
        with (src19 / "r57_19_open_paper_observation_positions.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=[
                "paper_position_id", "operator_id", "symbol", "direction", "regime_v2", "confidence_tier",
                "applied_budget_usd", "position_state", "paper_order_request_created", "real_order_request_created",
            ])
            writer.writeheader()
            writer.writerow({"paper_position_id": "P1", "operator_id": "LOCAL_OPERATOR", "symbol": "BTCUSDT", "direction": "LONG", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "applied_budget_usd": "250", "position_state": "OPEN_PAPER_OBSERVATION", "paper_order_request_created": "False", "real_order_request_created": "False"})
            writer.writerow({"paper_position_id": "P2", "operator_id": "LOCAL_OPERATOR", "symbol": "BNBUSDT", "direction": "LONG", "regime_v2": "EXTREME_BULL", "confidence_tier": "LOW", "applied_budget_usd": "125", "position_state": "OPEN_PAPER_OBSERVATION", "paper_order_request_created": "False", "real_order_request_created": "False"})

    def test_rebases_missing_entry_prices_and_calculates_pnl(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root)
            with patch.object(mod, "MEMORY_ROOT", root / "memory" / "auto_edge_discovery_engine_r56"), \
                 patch.object(mod, "SOURCE_R57_22_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_22_24h_regime_aware_paper_observation_final_attribution"), \
                 patch.object(mod, "SOURCE_R57_19_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_19_controlled_regime_aware_paper_observation_manual_start"), \
                 patch.object(mod, "OUTPUT_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"), \
                 patch.object(mod, "SOURCE_R57_22_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_22_24h_regime_aware_paper_observation_final_attribution" / "r57_22_24h_regime_aware_paper_observation_final_attribution_report.json"), \
                 patch.object(mod, "SOURCE_R57_19_POSITIONS", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_19_controlled_regime_aware_paper_observation_manual_start" / "r57_19_open_paper_observation_positions.csv"), \
                 patch.object(mod, "REPORT_JSON", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"), \
                 patch.object(mod, "ENTRY_REFERENCE_REPAIR_CSV", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_entry_reference_repair.csv"), \
                 patch.object(mod, "PUBLIC_PRICE_CYCLES_CSV", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_public_price_cycles.csv"), \
                 patch.object(mod, "POSITION_PNL_CSV", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_position_pnl_attribution.csv"), \
                 patch.object(mod, "FINAL_ATTRIBUTION_JSON", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_final_attribution.json"), \
                 patch.object(mod, "SAFETY_REVIEW_CSV", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_safety_boundary_review.csv"), \
                 patch.object(mod, "NEXT_RECOMMENDATION_JSON", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_next_step_recommendation.json"), \
                 patch.object(mod, "DASHBOARD_STATUS_JSON", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_dashboard_status.json"):
                prices = {("BTCUSDT", 1): 100.0, ("BTCUSDT", 2): 101.0, ("BNBUSDT", 1): 50.0, ("BNBUSDT", 2): 49.0}
                def fake_cycle(symbols, cycle_id, allow_public_network):
                    return [{"cycle_id": cycle_id, "symbol": s, "public_price": prices[(s, cycle_id)], "provider": "binance", "public_route": mod.PUBLIC_TICKER_ROUTE, "fetch_status": "OK", "latency_ms": 1.0} for s in symbols]
                with patch.object(mod, "_fetch_cycle_prices", side_effect=fake_cycle):
                    report = mod.run_review("LOCAL_OPERATOR", cycles=2, allow_public_network=True, sleep_seconds=0.0, overwrite=True, progress=False)
            self.assertTrue(report["r57_24_passed"])
            self.assertEqual(report["invalid_reference_count_repaired_or_rebased"], 2)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["live_trading"])
            self.assertAlmostEqual(report["total_public_price_refreshed_pnl_usd"], 0.0, places=6)

    def test_budget_as_reference_is_detected(self):
        self.assertTrue(mod._is_budget_misused_as_reference(125.0, 125.0))
        self.assertFalse(mod._is_budget_misused_as_reference(593.42, 125.0))

    def test_reference_plausibility_blocks_obvious_corruption(self):
        self.assertFalse(mod._is_reference_price_plausible(125.0, 593.42))
        self.assertTrue(mod._is_reference_price_plausible(590.0, 593.42))


if __name__ == "__main__":
    unittest.main()
