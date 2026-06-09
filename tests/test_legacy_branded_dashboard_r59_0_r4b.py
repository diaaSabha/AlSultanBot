import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

module_path = Path(__file__).resolve().parents[1] / "dashboard" / "legacy_branded_dashboard_r59_0_r4b.py"
spec = importlib.util.spec_from_file_location("legacy_branded_dashboard_r59_0_r4b", module_path)
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)


class LegacyBrandedDashboardR590R4BTests(unittest.TestCase):
    def _csv(self, path, rows):
        path.parent.mkdir(parents=True, exist_ok=True)
        if not rows:
            return
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)

    def test_dashboard_builds_without_runner_restart(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            (d / "latest_runtime_status.json").write_text(json.dumps({
                "active_regime": "SIDEWAYS",
                "detected_regime": "SIDEWAYS",
                "heartbeat_count": 7,
                "last_heartbeat_state": "ACTIVE",
                "closed_observation_count": 1,
                "open_observation_count": 2,
                "cost_hold_count": 3,
                "win_rate_percent": 100.0,
                "net_r_total": 1.2,
                "net_after_costs_pnl_usd": 0.33,
                "gross_public_price_pnl_usd": 0.5,
                "cost_aware_exit_gate_enabled": True,
                "cost_report_only": False,
                "cost_gate_enabled": True,
            }), encoding="utf-8")
            (d / "latest_supervised_heartbeat.json").write_text(json.dumps({"cycle_id": 7, "heartbeat_state": "ACTIVE"}), encoding="utf-8")
            self._csv(d / "r59_0_r4_edge_permission_ledger.csv", [
                {"cycle_id":"7","edge_id":"Edge #2","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT","risk_multiplier":"1.0","allowed":"True","decision":"ALLOWED","reason":"SIDEWAYS_ALLOW_FUNDING_SHORT"},
                {"cycle_id":"7","edge_id":"Edge #3","edge_type":"VOLATILITY_PULLBACK","symbol":"SOLUSDT","direction":"LONG","risk_multiplier":"0.5","allowed":"True","decision":"REDUCED","reason":"SIDEWAYS_VOLATILITY_PULLBACK_REDUCED"},
                {"cycle_id":"7","edge_id":"Edge #1","edge_type":"TREND_BULL_LONG","symbol":"BTCUSDT","direction":"LONG","risk_multiplier":"0","allowed":"False","decision":"BLOCKED","reason":"SIDEWAYS_BLOCK_TREND_CHASE"},
            ])
            self._csv(d / "r59_0_r4_portfolio_pnl_timeseries.csv", [
                {"cycle_id":"1","net_after_costs_pnl_usd":"0.1","win_rate_percent":"100","net_r_total":"0.5"},
                {"cycle_id":"7","net_after_costs_pnl_usd":"0.33","win_rate_percent":"100","net_r_total":"1.2"},
            ])
            self._csv(d / "r59_0_r4_open_observations.csv", [
                {"observation_id":"o1","edge_id":"Edge #2","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT","entry_cycle":"6","entry_price":"1600","applied_budget_usd":"125","estimated_round_trip_cost_usd":"0.1375"},
            ])
            self._csv(d / "r59_0_r4_closed_observations.csv", [
                {"observation_id":"c1","edge_id":"Edge #3","edge_type":"VOLATILITY_PULLBACK","symbol":"SOLUSDT","direction":"LONG","exit_cycle":"7","exit_price":"65.5","net_after_costs_pnl_usd":"0.33","net_r":"0.4","pnl_positive":"True","close_reason":"CLOSED_NET_PROFIT_TARGET"},
            ])
            self._csv(d / "r59_0_r4_cost_hold_ledger.csv", [
                {"observation_id":"h1","edge_id":"Edge #2","edge_type":"FUNDING_SHORT","symbol":"ETHUSDT","direction":"SHORT","cycle_id":"7","hold_reason":"COST_NOT_COVERED_HOLD","gross_unrealized_pnl_usd":"0.01","net_unrealized_after_costs_usd":"-0.12","required_net_profit_usd":"0.1375","observation_age_cycles":"2"},
            ])
            self._csv(d / "r59_0_r4_regime_transition_ledger.csv", [
                {"cycle_id":"7","detected_regime":"SIDEWAYS","active_regime":"SIDEWAYS","confidence_points":"5","confidence_ratio":"0.625","transition_accepted":"True","rejection_reason":"NO_CHANGE","cooldown_remaining":"0"},
            ])
            out = d / "dash.html"
            summary = mod.render_dashboard(d, out)
            html = out.read_text(encoding="utf-8")
            self.assertTrue(summary["ui_only"])
            self.assertFalse(summary["runner_logic_changed"])
            self.assertFalse(summary["restart_required"])
            self.assertTrue(out.exists())
            self.assertIn("AL SULTAN", html.upper())
            self.assertIn("Win Rate", html)
            self.assertIn("Execution Locks", html)
            self.assertIn("Cost Hold Ledger", html)
            self.assertIn("No Real Orders", html)

if __name__ == "__main__":
    unittest.main()
