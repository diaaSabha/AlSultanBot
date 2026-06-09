from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import dynamic_regime_symbol_matched_hedge_repair_r57_14 as mod


class R5714DynamicRegimeSymbolMatchedHedgeRepairTests(unittest.TestCase):
    def test_classifier_contract(self):
        self.assertEqual(mod.classify_regime(1.2, 0.006, 70.0), "BULL")
        self.assertEqual(mod.classify_regime(-0.8, -0.006, 30.0), "BEAR")
        self.assertEqual(mod.classify_regime(0.1, 0.0, 50.0), "RANGING")

    def test_bull_budget_model_matches_required_symbol_coverage(self):
        rows = mod.build_symbol_coverage_rows("BULL")
        by_symbol = {r["symbol"]: r for r in rows}
        self.assertEqual(by_symbol["BTCUSDT"]["short_budget_usd"], 100.0)
        self.assertEqual(by_symbol["BTCUSDT"]["long_budget_usd"], 200.0)
        self.assertEqual(by_symbol["BNBUSDT"]["long_budget_usd"], 100.0)
        self.assertEqual(by_symbol["SOLUSDT"]["long_budget_usd"], 100.0)
        self.assertTrue(all(r["coverage_target_met"] for r in rows))

    def test_run_creates_no_activation_repair_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            mem = root / "memory" / "auto_edge_discovery_engine_r56"
            mem.mkdir(parents=True)
            r13_dir = mem / "r57_13_early_stopped_portfolio_failure_attribution_review"
            r13_dir.mkdir(parents=True)
            (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
                "closed_position_count": 4,
                "total_session_pnl_usd": -200.0,
                "total_session_r": -2.0,
                "live_trading": False,
                "real_order_request_created": False,
                "real_order_submitted": False,
            }), encoding="utf-8")
            (r13_dir / "r57_13_failure_attribution_report.json").write_text(json.dumps({
                "regime_proxy": "BULL_PROXY",
                "btc_observed_move_pct": 2.63,
                "dynamic_hedge_required": True,
                "symbol_matched_hedge_required": True,
            }), encoding="utf-8")
            fieldnames = [
                "created_utc", "last_update_at", "closed_utc", "paper_position_id", "edge_id", "edge_slot",
                "symbol", "direction", "entry_price", "latest_price", "exit_price", "risk_budget_usd",
                "realized_r", "unrealized_r", "paper_pnl_usd", "paper_unrealized_pnl_usd", "close_reason", "status",
                "paper_order_request_created", "real_order_request_created", "real_order_submitted", "live_trading",
            ]
            rows = [
                {"created_utc":"t1", "last_update_at":"t2", "closed_utc":"t2", "paper_position_id":"1", "edge_id":"LONG", "edge_slot":"LONG_HEDGE_EDGE", "symbol":"BTCUSDT", "direction":"BUY_PAPER", "entry_price":"100", "latest_price":"102", "exit_price":"102", "risk_budget_usd":"100", "realized_r":"4", "unrealized_r":"", "paper_pnl_usd":"400", "paper_unrealized_pnl_usd":"", "close_reason":"TTL", "status":"CLOSED", "paper_order_request_created":"False", "real_order_request_created":"False", "real_order_submitted":"False", "live_trading":"False"},
                {"created_utc":"t1", "last_update_at":"t2", "closed_utc":"t2", "paper_position_id":"2", "edge_id":"S1", "edge_slot":"SHORT_EDGE_1", "symbol":"BTCUSDT", "direction":"SELL_PAPER", "entry_price":"100", "latest_price":"102", "exit_price":"102", "risk_budget_usd":"100", "realized_r":"-4", "unrealized_r":"", "paper_pnl_usd":"-400", "paper_unrealized_pnl_usd":"", "close_reason":"TTL", "status":"CLOSED", "paper_order_request_created":"False", "real_order_request_created":"False", "real_order_submitted":"False", "live_trading":"False"},
                {"created_utc":"t1", "last_update_at":"t2", "closed_utc":"t2", "paper_position_id":"3", "edge_id":"S2", "edge_slot":"SHORT_EDGE_2", "symbol":"BNBUSDT", "direction":"SELL_PAPER", "entry_price":"100", "latest_price":"102", "exit_price":"102", "risk_budget_usd":"100", "realized_r":"-4", "unrealized_r":"", "paper_pnl_usd":"-400", "paper_unrealized_pnl_usd":"", "close_reason":"TTL", "status":"CLOSED", "paper_order_request_created":"False", "real_order_request_created":"False", "real_order_submitted":"False", "live_trading":"False"},
            ]
            with (mem / "r57_12_closed_positions.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames); w.writeheader(); w.writerows(rows)
            with (mem / "r57_12_open_positions.csv").open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames); w.writeheader()
            out = mem / "r57_14_dynamic_regime_symbol_matched_hedge_repair"
            with patch.object(mod, "MEMORY_DIR", mem), patch.object(mod, "SOURCE_REPORT", mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json"), patch.object(mod, "SOURCE_R57_13_REPORT", r13_dir / "r57_13_failure_attribution_report.json"), patch.object(mod, "CLOSED_POSITIONS", mem / "r57_12_closed_positions.csv"), patch.object(mod, "OPEN_POSITIONS", mem / "r57_12_open_positions.csv"):
                report = mod.run(output_dir=out, overwrite=True, progress=False)
            self.assertTrue(report["r57_14_passed"])
            self.assertFalse(report["activation_allowed"])
            self.assertFalse(report["real_order_request_created"])
            self.assertEqual(report["classified_regime"], "BULL")
            self.assertTrue((out / "r57_14_regime_classification.csv").exists())
            self.assertTrue((out / "r57_14_symbol_hedge_coverage.csv").exists())
            self.assertTrue((out / "r57_14_contract_review.json").exists())


if __name__ == "__main__":
    unittest.main()
