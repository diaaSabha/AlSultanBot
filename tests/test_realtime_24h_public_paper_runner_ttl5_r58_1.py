import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import realtime_24h_public_paper_runner_ttl5_r58_1 as mod

class R581RealtimeTTL5Tests(unittest.TestCase):
    def _setup_sources(self, root: Path):
        mem = root / "memory" / "auto_edge_discovery_engine_r56"
        r58 = mem / "r58_0_72h_public_paper_observation_mega_step"
        r57 = mem / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"
        r58.mkdir(parents=True)
        r57.mkdir(parents=True)
        (r58 / "r58_0_72h_public_paper_observation_mega_step_report.json").write_text(json.dumps({"r58_0_passed": True}), encoding="utf-8")
        (r57 / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json").write_text(json.dumps({"r57_24_passed": True, "entry_reference_integrity_passed": True}), encoding="utf-8")
        with (r57 / "r57_24_entry_reference_repair.csv").open("w", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=["paper_position_id","symbol","direction","applied_budget_usd","repaired_entry_price","repair_source"])
            writer.writeheader()
            writer.writerow({"paper_position_id":"P1","symbol":"BTCUSDT","direction":"LONG","applied_budget_usd":"250","repaired_entry_price":"60000","repair_source":"TEST"})
            writer.writerow({"paper_position_id":"P2","symbol":"BNBUSDT","direction":"LONG","applied_budget_usd":"125","repaired_entry_price":"600","repair_source":"TEST"})
        return mem

    def test_realtime_ttl5_passes_and_closes_positions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_sources(root)
            with patch.object(mod, "MEMORY_ROOT", root / "memory" / "auto_edge_discovery_engine_r56"), \
                 patch.object(mod, "SOURCE_R58_0_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r58_0_72h_public_paper_observation_mega_step"), \
                 patch.object(mod, "SOURCE_R57_24_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution"), \
                 patch.object(mod, "OUTPUT_DIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r58_1_realtime_24h_public_paper_runner_ttl5"):
                mod.SOURCE_R58_0_REPORT = mod.SOURCE_R58_0_DIR / "r58_0_72h_public_paper_observation_mega_step_report.json"
                mod.SOURCE_R57_24_REPORT = mod.SOURCE_R57_24_DIR / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"
                mod.SOURCE_R57_24_ENTRY_REPAIR = mod.SOURCE_R57_24_DIR / "r57_24_entry_reference_repair.csv"
                mod.REPORT_JSON = mod.OUTPUT_DIR / "r58_1_realtime_24h_public_paper_runner_ttl5_report.json"
                mod.PUBLIC_PRICE_CYCLES_CSV = mod.OUTPUT_DIR / "r58_1_public_price_cycles.csv"
                mod.POSITION_LIFECYCLE_CSV = mod.OUTPUT_DIR / "r58_1_position_lifecycle_ledger.csv"
                mod.PORTFOLIO_TIMESERIES_CSV = mod.OUTPUT_DIR / "r58_1_portfolio_pnl_timeseries.csv"
                mod.CLOSED_POSITIONS_CSV = mod.OUTPUT_DIR / "r58_1_closed_paper_positions.csv"
                mod.HWM_REVIEW_CSV = mod.OUTPUT_DIR / "r58_1_hwm_profit_locking_review.csv"
                mod.CIRCUIT_BREAKER_REVIEW_CSV = mod.OUTPUT_DIR / "r58_1_circuit_breaker_review.csv"
                mod.FINAL_REVIEW_JSON = mod.OUTPUT_DIR / "r58_1_final_realtime_24h_review.json"
                mod.DASHBOARD_STATUS_JSON = mod.OUTPUT_DIR / "r58_1_dashboard_status.json"
                mod.SAFETY_REVIEW_CSV = mod.OUTPUT_DIR / "r58_1_safety_boundary_review.csv"
                def fake_price(symbol):
                    base = {"BTCUSDT": 60000.0, "BNBUSDT": 600.0}[symbol]
                    fake_price.calls += 1
                    return base + fake_price.calls, 1.0, "OK"
                fake_price.calls = 0
                with patch.object(mod, "fetch_public_price", side_effect=fake_price):
                    rep = mod.run_review("LOCAL_OPERATOR", cycles=6, hours=24.0, position_ttl_cycles=5, allow_public_network=True, sleep_seconds=0, overwrite=True, progress=False)
                self.assertTrue(rep["r58_1_passed"])
                self.assertEqual(rep["position_ttl_cycles"], 5)
                self.assertGreater(rep["closed_paper_position_count"], 0)
                self.assertFalse(rep["real_order_submitted"])

    def test_public_network_flag_required(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_sources(root)
            with patch.object(mod, "SOURCE_R58_0_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r58_0_72h_public_paper_observation_mega_step" / "r58_0_72h_public_paper_observation_mega_step_report.json"), \
                 patch.object(mod, "SOURCE_R57_24_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"), \
                 patch.object(mod, "SOURCE_R57_24_ENTRY_REPAIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_entry_reference_repair.csv"), \
                 patch.object(mod, "OUTPUT_DIR", root / "out"):
                mod.REPORT_JSON = mod.OUTPUT_DIR / "report.json"
                mod.PUBLIC_PRICE_CYCLES_CSV = mod.OUTPUT_DIR / "prices.csv"
                mod.POSITION_LIFECYCLE_CSV = mod.OUTPUT_DIR / "life.csv"
                mod.PORTFOLIO_TIMESERIES_CSV = mod.OUTPUT_DIR / "portfolio.csv"
                mod.CLOSED_POSITIONS_CSV = mod.OUTPUT_DIR / "closed.csv"
                mod.HWM_REVIEW_CSV = mod.OUTPUT_DIR / "hwm.csv"
                mod.CIRCUIT_BREAKER_REVIEW_CSV = mod.OUTPUT_DIR / "cb.csv"
                mod.FINAL_REVIEW_JSON = mod.OUTPUT_DIR / "final.json"
                mod.DASHBOARD_STATUS_JSON = mod.OUTPUT_DIR / "dash.json"
                mod.SAFETY_REVIEW_CSV = mod.OUTPUT_DIR / "safety.csv"
                rep = mod.run_review("LOCAL_OPERATOR", cycles=2, hours=24.0, position_ttl_cycles=5, allow_public_network=False, sleep_seconds=0, overwrite=True, progress=False)
                self.assertFalse(rep["r58_1_passed"])
                self.assertIn("SOURCE_OR_PUBLIC_PRICE_OR_TTL_VALIDATION_FAILED", rep["blocker_summary"])

    def test_wrong_ttl_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._setup_sources(root)
            with patch.object(mod, "SOURCE_R58_0_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r58_0_72h_public_paper_observation_mega_step" / "r58_0_72h_public_paper_observation_mega_step_report.json"), \
                 patch.object(mod, "SOURCE_R57_24_REPORT", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution_report.json"), \
                 patch.object(mod, "SOURCE_R57_24_ENTRY_REPAIR", root / "memory" / "auto_edge_discovery_engine_r56" / "r57_24_live_public_reference_integrity_multi_cycle_24h_attribution" / "r57_24_entry_reference_repair.csv"), \
                 patch.object(mod, "OUTPUT_DIR", root / "out2"), patch.object(mod, "fetch_public_price", return_value=(60001.0, 1.0, "OK")):
                mod.REPORT_JSON = mod.OUTPUT_DIR / "report.json"
                mod.PUBLIC_PRICE_CYCLES_CSV = mod.OUTPUT_DIR / "prices.csv"
                mod.POSITION_LIFECYCLE_CSV = mod.OUTPUT_DIR / "life.csv"
                mod.PORTFOLIO_TIMESERIES_CSV = mod.OUTPUT_DIR / "portfolio.csv"
                mod.CLOSED_POSITIONS_CSV = mod.OUTPUT_DIR / "closed.csv"
                mod.HWM_REVIEW_CSV = mod.OUTPUT_DIR / "hwm.csv"
                mod.CIRCUIT_BREAKER_REVIEW_CSV = mod.OUTPUT_DIR / "cb.csv"
                mod.FINAL_REVIEW_JSON = mod.OUTPUT_DIR / "final.json"
                mod.DASHBOARD_STATUS_JSON = mod.OUTPUT_DIR / "dash.json"
                mod.SAFETY_REVIEW_CSV = mod.OUTPUT_DIR / "safety.csv"
                rep = mod.run_review("LOCAL_OPERATOR", cycles=5, hours=24.0, position_ttl_cycles=4, allow_public_network=True, sleep_seconds=0, overwrite=True, progress=False)
                self.assertFalse(rep["r58_1_passed"])

if __name__ == "__main__":
    unittest.main()
