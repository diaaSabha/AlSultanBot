import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from data import early_stopped_portfolio_failure_attribution_review_r57_13 as mod


class R5713FailureAttributionTests(unittest.TestCase):
    def _write_csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        fields = [
            "created_utc","last_update_at","closed_utc","session_id","paper_position_id","edge_id","edge_slot","mechanism","symbol","direction","entry_price","latest_price","exit_price","entry_price_source_field","latest_price_source_field","exit_price_source_field","risk_budget_usd","age_cycles","ttl_cycles_remaining","unrealized_r","realized_r","paper_unrealized_pnl_usd","paper_pnl_usd","close_reason","status","paper_order_request_created","real_order_request_created","real_order_submitted","live_trading"
        ]
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader(); w.writerows(rows)

    def test_review_calculates_regime_and_symbol_hedges(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            mem = root / "memory" / "auto_edge_discovery_engine_r56"
            mem.mkdir(parents=True)
            (mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json").write_text(json.dumps({
                "r57_12_r1_passed": True,
                "max_paper_capital_usd": 10000,
                "ttl_matches_previous_r56_lifecycle": True,
                "position_ttl_cycles": 5,
                "minimum_close_age_cycles": 2,
                "continuous_pump_refill_enabled": True,
            }), encoding="utf-8")
            base = dict(created_utc="2026-01-01T00:00:00+00:00", last_update_at="", closed_utc="2026-01-01T00:05:00+00:00", session_id="S", paper_position_id="P", edge_id="E", edge_slot="SHORT_EDGE_1", mechanism="M", entry_price_source_field="lastPrice", latest_price_source_field="lastPrice", exit_price_source_field="lastPrice", risk_budget_usd="100", age_cycles="5", ttl_cycles_remaining="0", unrealized_r="0", close_reason="TTL_EXPIRED_NORMALIZED_LAST_PRICE", status="CLOSED_PAPER_OBSERVATION", paper_order_request_created="False", real_order_request_created="False", real_order_submitted="False", live_trading="False")
            closed = []
            closed.append({**base, "symbol":"BTCUSDT", "direction":"BUY_PAPER", "entry_price":"100", "latest_price":"101", "exit_price":"101", "realized_r":"2", "paper_unrealized_pnl_usd":"200", "paper_pnl_usd":"200", "edge_slot":"LONG_HEDGE_EDGE"})
            closed.append({**base, "symbol":"BTCUSDT", "direction":"SELL_PAPER", "entry_price":"100", "latest_price":"101", "exit_price":"101", "realized_r":"-2", "paper_unrealized_pnl_usd":"-200", "paper_pnl_usd":"-200", "edge_slot":"SHORT_EDGE_1"})
            closed.append({**base, "symbol":"BNBUSDT", "direction":"SELL_PAPER", "entry_price":"100", "latest_price":"101", "exit_price":"101", "realized_r":"-2", "paper_unrealized_pnl_usd":"-200", "paper_pnl_usd":"-200", "edge_slot":"SHORT_EDGE_2"})
            closed.append({**base, "symbol":"SOLUSDT", "direction":"SELL_PAPER", "entry_price":"50", "latest_price":"51", "exit_price":"51", "realized_r":"-4", "paper_unrealized_pnl_usd":"-400", "paper_pnl_usd":"-400", "edge_slot":"SHORT_EDGE_1"})
            self._write_csv(mem / "r57_12_closed_positions.csv", closed)
            open_rows = []
            open_rows.append({**base, "closed_utc":"", "symbol":"BTCUSDT", "direction":"BUY_PAPER", "entry_price":"101", "latest_price":"102", "exit_price":"", "realized_r":"", "unrealized_r":"2", "paper_unrealized_pnl_usd":"200", "paper_pnl_usd":"", "status":"OPEN_PAPER_OBSERVATION", "edge_slot":"LONG_HEDGE_EDGE"})
            open_rows.append({**base, "closed_utc":"", "symbol":"BNBUSDT", "direction":"SELL_PAPER", "entry_price":"101", "latest_price":"102", "exit_price":"", "realized_r":"", "unrealized_r":"-2", "paper_unrealized_pnl_usd":"-200", "paper_pnl_usd":"", "status":"OPEN_PAPER_OBSERVATION", "edge_slot":"SHORT_EDGE_2"})
            self._write_csv(mem / "r57_12_open_positions.csv", open_rows)
            with patch.object(mod, "MEMORY_DIR", mem), patch.object(mod, "OUTPUT_DIR", mem / "r57_13_early_stopped_portfolio_failure_attribution_review"), patch.object(mod, "REPORT_JSON", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_failure_attribution_report.json"), patch.object(mod, "EDGE_ATTRIBUTION_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_edge_attribution.csv"), patch.object(mod, "SYMBOL_ATTRIBUTION_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_symbol_attribution.csv"), patch.object(mod, "SHORT_UPSIDE_SENSITIVITY_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_short_upside_sensitivity.csv"), patch.object(mod, "CURRENT_OPEN_EXPOSURE_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_current_open_exposure.csv"), patch.object(mod, "HEDGE_RECOMMENDATIONS_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_symbol_matched_hedge_recommendations.csv"), patch.object(mod, "LOSS_CLUSTERS_CSV", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_loss_clusters.csv"), patch.object(mod, "REGIME_DYNAMIC_HEDGE_CONTRACT_JSON", mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_regime_dynamic_hedge_contract.json"), patch.object(mod, "REPORT_CANDIDATES", [mem / "r57_12_24h_controlled_paper_portfolio_observation_report.json"]), patch.object(mod, "DASHBOARD_STATUS", mem / "r57_12_dashboard_status.json"), patch.object(mod, "OPEN_POSITIONS_CSV", mem / "r57_12_open_positions.csv"), patch.object(mod, "CLOSED_POSITIONS_CSV", mem / "r57_12_closed_positions.csv"):
                report = mod.run(overwrite=True, progress=False)
            self.assertTrue(report["r57_13_passed"])
            self.assertTrue(report["dynamic_hedge_required"])
            self.assertTrue(report["symbol_matched_hedge_required"])
            recs = list(csv.DictReader((mem / "r57_13_early_stopped_portfolio_failure_attribution_review" / "r57_13_symbol_matched_hedge_recommendations.csv").open(encoding="utf-8")))
            bnb = [r for r in recs if r["symbol"] == "BNBUSDT"][0]
            self.assertGreater(float(bnb["recommended_min_additional_long_budget_usd"]), 0)

    def test_safety_flags_no_runtime_activation(self):
        text = Path(mod.__file__).read_text(encoding="utf-8")
        self.assertIn('"network_used": False', text)
        self.assertIn('"real_order_request_created": False', text)
        self.assertIn('"live_trading": False', text)


if __name__ == "__main__":
    unittest.main()
