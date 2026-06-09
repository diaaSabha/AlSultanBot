from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import autoedge_24h_controlled_paper_portfolio_observation_lifecycle_ttl_repair_r57_12_r1 as mod


class R5712R1LifecycleTTLRepairTests(unittest.TestCase):
    def _seed_source(self, root: Path) -> Path:
        mem = root / mod.OUTPUT_DIR
        mem.mkdir(parents=True, exist_ok=True)
        (mem / mod.SOURCE_R57_11_REPORT.name).write_text(json.dumps({
            "r57_11_passed": True,
            "signal_pump_started": True,
            "ledger_writer_started": True,
            "price_integrity_passed": True,
            "risk_engine_final_authority": True,
            "max_paper_positions": 5,
            "portfolio_edge_count": 3,
            "short_edge_count": 2,
            "long_edge_count": 1,
        }), encoding="utf-8")
        (mem / mod.SOURCE_R57_11_RUNTIME_STATE.name).write_text(json.dumps({
            "paper_portfolio_started": True,
            "session_id": "TEST_SESSION",
            "max_paper_positions": 5,
        }), encoding="utf-8")
        rows = [
            {"created_utc":"t0","last_update_at":"t0","closed_utc":"","session_id":"TEST_SESSION","paper_position_id":"P1_BTC_LONG","edge_id":"R57_2_LONG_R57_2_MARKET_BREADTH_UPSIDE_Q90","edge_slot":"LONG_HEDGE_EDGE","mechanism":"MARKET_WIDE_UPSIDE_BREADTH","symbol":"BTCUSDT","direction":"BUY_PAPER","entry_price":"100.0","latest_price":"100.0","exit_price":"","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","exit_price_source_field":"","risk_budget_usd":"100.0","age_cycles":"0","unrealized_r":"0","realized_r":"","paper_unrealized_pnl_usd":"0","paper_pnl_usd":"","close_reason":"","status":"OPEN_PAPER_OBSERVATION","paper_order_request_created":"False","real_order_request_created":"False","real_order_submitted":"False","live_trading":"False"},
            {"created_utc":"t0","last_update_at":"t0","closed_utc":"","session_id":"TEST_SESSION","paper_position_id":"P2_SOL_SHORT","edge_id":"EDGE_1_R55_VOLATILE_TRANSITION_FUNDING_EXTREME_SHORT","edge_slot":"SHORT_EDGE_1","mechanism":"LIQUIDATION_CASCADE","symbol":"SOLUSDT","direction":"SELL_PAPER","entry_price":"100.0","latest_price":"100.0","exit_price":"","entry_price_source_field":"lastPrice","latest_price_source_field":"lastPrice","exit_price_source_field":"","risk_budget_usd":"100.0","age_cycles":"0","unrealized_r":"0","realized_r":"","paper_unrealized_pnl_usd":"0","paper_pnl_usd":"","close_reason":"","status":"OPEN_PAPER_OBSERVATION","paper_order_request_created":"False","real_order_request_created":"False","real_order_submitted":"False","live_trading":"False"},
        ]
        with (mem / mod.SOURCE_R57_11_OPEN_POSITIONS.name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=mod.OPEN_FIELDNAMES)
            writer.writeheader(); writer.writerows(rows)
        with (mem / mod.SOURCE_R57_11_LEDGER.name).open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=mod.OPEN_FIELDNAMES)
            writer.writeheader(); writer.writerows(rows)
        return mem

    def test_old_lifecycle_ttl_constants_restored(self):
        self.assertEqual(mod.POSITION_TTL_CYCLES, 5)
        self.assertEqual(mod.MIN_CLOSE_AGE_CYCLES, 2)
        self.assertNotEqual(mod.POSITION_TTL_CYCLES, int(mod.DEFAULT_TARGET_HOURS * 60))

    def test_overwrite_cycle_starts_from_r57_11_and_no_orders(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); mem = self._seed_source(root)
            with patch.object(mod, "local_public_snapshot", return_value=[
                {"symbol":"BTCUSDT","lastPrice":"100.0","priceChangePercent":"0","quoteVolume":"1"},
                {"symbol":"SOLUSDT","lastPrice":"100.0","priceChangePercent":"0","quoteVolume":"1"},
            ]):
                report = mod.run_observation_cycle(root=root, overwrite=True, allow_public_network=False)
            self.assertTrue(report["r57_12_r1_passed"])
            self.assertEqual(report["position_ttl_cycles"], 5)
            self.assertEqual(report["minimum_close_age_cycles"], 2)
            self.assertFalse(report["paper_order_request_created"])
            self.assertFalse(report["real_order_request_created"])
            self.assertFalse(report["real_order_submitted"])
            self.assertFalse(report["live_trading"])
            self.assertTrue((mem / mod.COMPAT_DASHBOARD_STATUS_JSON.name).exists())

    def test_min_close_age_blocks_immediate_stop(self):
        row = {"paper_position_id":"P","symbol":"BTCUSDT","direction":"BUY_PAPER","entry_price":"100","latest_price":"100","risk_budget_usd":"100","age_cycles":"0","session_id":"S","edge_id":"E","edge_slot":"SLOT","mechanism":"M"}
        latest = {"BTCUSDT": 99.0}
        still, closed, events, rejections = mod.update_and_close_positions([row], latest, "now", "cycle", 10000)
        self.assertEqual(len(closed), 0)
        self.assertEqual(len(still), 1)
        self.assertTrue(any(r["rejection_code"] == "MIN_AGE_CLOSE_BLOCKED" for r in rejections))

    def test_ttl_closes_at_five_cycles_and_refills(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); mem = self._seed_source(root)
            with patch.object(mod, "local_public_snapshot", return_value=[
                {"symbol":"BTCUSDT","lastPrice":"100.0","priceChangePercent":"0","quoteVolume":"1"},
                {"symbol":"SOLUSDT","lastPrice":"100.0","priceChangePercent":"0","quoteVolume":"1"},
            ]):
                mod.run_observation_cycle(root=root, overwrite=True, allow_public_network=False)
                for _ in range(5):
                    report = mod.run_observation_cycle(root=root, append=True, allow_public_network=False)
            closed = list(csv.DictReader((mem / mod.CLOSED_POSITIONS_CSV.name).open(encoding="utf-8")))
            self.assertGreaterEqual(len(closed), 1)
            self.assertTrue(any(r["close_reason"] == "TTL_EXPIRED_NORMALIZED_LAST_PRICE" for r in closed))
            self.assertLessEqual(report["open_position_count"], 5)
            self.assertTrue(report["continuous_pump_refill_enabled"])

    def test_missing_source_blocks(self):
        with tempfile.TemporaryDirectory() as td:
            report = mod.run_observation_cycle(root=Path(td), overwrite=True, allow_public_network=False)
            self.assertFalse(report["r57_12_r1_passed"])
            self.assertIn("SOURCE_R57_11_REPORT_MISSING", report["blocker_summary"])


if __name__ == "__main__":
    unittest.main()
